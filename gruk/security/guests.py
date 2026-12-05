"""Individual quick customers; a signed browser visit owns signup retries."""
from hashlib import sha256
import secrets
from flask import current_app, session
from itsdangerous import URLSafeTimedSerializer, BadSignature
from pyodbc import IntegrityError
from gruk.database.connection import get_connection
from gruk.security.passwords import hash_password
from gruk.security.registration import RegistrationError
from gruk.security.names import validate_name

RACES = ('goblin', 'orc', 'troll', 'ogre', 'tiefling', 'dragonborn')
STARTS = {
    'goblin': ('Nib', 'Sk', 'Sn', 'Gib', 'Zik', 'Grib', 'Tik', 'Nob'),
    'orc': ('Brak', 'Gr', 'Kr', 'Zug', 'Urg', 'Bor', 'Gor', 'Drak'),
    'troll': ('Dro', 'Dur', 'Tr', 'Vur', 'Brum', 'Tor', 'Hruk', 'Drun'),
    'ogre': ('Ruk', 'Th', 'Grom', 'Brog', 'Grum', 'Mog', 'Hrog', 'Krog'),
    'tiefling': ('Ziv', 'Ny', 'Vex', 'Zar', 'Vel', 'Riv', 'Sy', 'Ish'),
    'dragonborn': ('Var', 'Karr', 'Drax', 'Vark', 'Kor', 'Rhaz', 'Zar', 'Skar'),
}
ENDS = ('', 'a', 'ak', 'og', 'uk', 'ix', 'esh', 'arn', 'okk', 'ik', 'az', 'un', 'eth', 'ra', 'ash', 'or')


def signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='quick-character')


def choices():
    nonce = session.setdefault('quick_signup', secrets.token_urlsafe(32))
    names = set()
    offers = []
    for race in RACES:
        while True:
            name = secrets.choice(STARTS[race]) + secrets.choice(ENDS) + secrets.choice(('', '', 'a', 'i', 'o'))
            _, error, prohibited = validate_name(name)
            if len(name) >= 3 and not error and not prohibited and name.casefold() not in names and name.casefold() not in {'gruk', 'grog', 'morg', 'nix', 'durn', 'zug', 'thrak', 'vesh', 'karr'}:
                names.add(name.casefold())
                break
        offers.append(dict(name=name, race=race, token=signer().dumps(dict(nonce=nonce, name=name, race=race))))
    return offers


def register_guest(token):
    try:
        offer = signer().loads(token, max_age=4 * 60 * 60)
        if offer['nonce'] != session.get('quick_signup') or offer['race'] not in RACES:
            raise ValueError()
    except (BadSignature, ValueError, TypeError, KeyError):
        raise RegistrationError('Choose a fresh character and try again.') from None
    key = sha256(offer['nonce'].encode()).hexdigest()
    # Unusable random password; only claiming can establish a known password.
    hashed = hash_password(secrets.token_urlsafe(40))
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute('SET XACT_ABORT ON')
        cursor.execute('''DECLARE @result int;
            EXEC @result=sys.sp_getapplock @Resource=?, @LockMode='Exclusive',
                @LockOwner='Transaction', @LockTimeout=5000;
            IF @result<0 THROW 51000, 'Signup busy', 1;''', 'guest:' + key)
        row = cursor.execute('''SELECT customerId,userid,password,isActive,authVersion
            FROM customer WHERE guestKey=? AND isGuest=1 AND isActive=1''', key).fetchone()
        if row is None:
            row = cursor.execute('''INSERT INTO customer
                (userid,password,isAdmin,isActive,authVersion,isGuest,characterRace,guestKey)
                OUTPUT INSERTED.customerId,INSERTED.userid,INSERTED.password,INSERTED.isActive,INSERTED.authVersion
                VALUES (?,?,0,1,1,1,?,?)''', offer['name'], hashed, offer['race'], key).fetchone()
        connection.commit()
        return row
    except IntegrityError:
        connection.rollback()
        raise RegistrationError('That name was just taken. Roll new names and choose again.') from None
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def claim_guest(customer_id, password, confirmation):
    if not isinstance(password, str) or not 4 <= len(password) <= 128:
        raise RegistrationError('Use a password between 4 and 128 characters.')
    if password != confirmation:
        raise RegistrationError('The passwords do not match.')
    hashed = hash_password(password)
    connection = get_connection()
    try:
        row = connection.cursor().execute('''UPDATE customer
            SET password=?,isGuest=0,guestKey=NULL,authVersion=authVersion+1
            OUTPUT INSERTED.customerId,INSERTED.userid,INSERTED.password,INSERTED.isActive,INSERTED.authVersion
            WHERE customerId=? AND isGuest=1 AND isAdmin=0 AND isActive=1''', hashed, customer_id).fetchone()
        if row is None:
            raise RegistrationError('This account already has a password. Sign in with it.')
        connection.commit()
        return row
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
