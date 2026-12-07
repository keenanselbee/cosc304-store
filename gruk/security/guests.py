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

# Unclaimed customers are excluded from password login. This random Argon2id
# placeholder is shared only as an unusable field value, never as identity or a
# credential. Generate it once per worker instead of hashing for every arrival.
# Claiming atomically replaces it with a fresh hash and clears isGuest.
_UNCLAIMED_PASSWORD_HASH = hash_password(secrets.token_urlsafe(40))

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
MIDDLES = ('ba', 'da', 'ga', 'ka', 'la', 'ma', 'na', 'ra',
           'ri', 'ro', 'sha', 'ta', 'va', 'za', 'zu', 'lo')


class GuestNameTaken(RegistrationError):
    """A valid browser-owned offer lost a race for its public display name."""
    def __init__(self, race):
        super().__init__('That name was just taken. Roll new names and choose again.')
        self.race = race


def generated_name(race, names):
    # Two short syllables spread simultaneous offers over a much larger pool.
    # Public names remain cosmetic; the signed visit and customerId own signup.
    for _ in range(64):
        name = (secrets.choice(STARTS[race]) + secrets.choice(MIDDLES)
                + secrets.choice(MIDDLES) + secrets.choice(ENDS))
        _, error, prohibited = validate_name(name)
        if not error and not prohibited and name.casefold() not in names:
            return name
    raise RegistrationError('Unable to offer fresh names. Please try again.')


def signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='quick-character')


def choices():
    nonce = session.setdefault('quick_signup', secrets.token_urlsafe(32))
    names = {'gruk', 'grog', 'morg', 'nix', 'durn', 'zug', 'thrak', 'vesh', 'karr'}
    candidates = {}
    for _ in range(4):
        for race in RACES:
            if race not in candidates:
                name = generated_name(race, names)
                names.add(name.casefold())
                candidates[race] = name
        connection = get_connection()
        try:
            taken = {row[0].casefold() for row in connection.cursor().execute(
                'SELECT userid FROM customer WHERE userid IN (?,?,?,?,?,?)',
                *[candidates[race] for race in RACES]).fetchall()}
        finally:
            connection.close()
        candidates = {race: name for race, name in candidates.items() if name.casefold() not in taken}
        if len(candidates) == len(RACES):
            return [dict(name=candidates[race], race=race,
                         token=signer().dumps(dict(nonce=nonce, name=candidates[race], race=race)))
                    for race in RACES]
    raise RegistrationError('Unable to offer fresh names. Please try again.')


def register_guest(token):
    try:
        offer = signer().loads(token, max_age=4 * 60 * 60)
        if offer['nonce'] != session.get('quick_signup') or offer['race'] not in RACES:
            raise ValueError()
    except (BadSignature, ValueError, TypeError, KeyError):
        raise RegistrationError('Choose a fresh character and try again.') from None
    key = sha256(offer['nonce'].encode()).hexdigest()
    # A timed-out successful signup can retry without another insert transaction.
    # Name conflicts also fail early. Neither read grants identity
    # by name; the transaction below remains the authority for concurrent inserts.
    connection = get_connection()
    try:
        row = connection.cursor().execute('''SELECT customerId,userid,password,isActive,authVersion
            FROM customer WHERE guestKey=? AND isGuest=1 AND isActive=1''', key).fetchone()
        if row is not None:
            return row
        if connection.cursor().execute('SELECT customerId FROM customer WHERE userid=?', offer['name']).fetchone():
            raise GuestNameTaken(offer['race'])
    finally:
        connection.close()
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
                VALUES (?,?,0,1,1,1,?,?)''', offer['name'], _UNCLAIMED_PASSWORD_HASH, offer['race'], key).fetchone()
        connection.commit()
        return row
    except IntegrityError:
        connection.rollback()
        raise GuestNameTaken(offer['race']) from None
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
