"""Account creation shared by the registration page and Gruk's entrance popup."""
from pyodbc import IntegrityError
from gruk.database.connection import get_connection
from gruk.security.names import validate_name
from gruk.security.passwords import hash_password


class RegistrationError(ValueError):
    def __init__(self, message, prohibited=False):
        super().__init__(message)
        self.prohibited = prohibited


def register_customer(username, password):
    name, error, prohibited = validate_name(username)
    if prohibited:
        raise RegistrationError('Choose an appropriate public username.', True)
    if error:
        raise RegistrationError(error)
    if not isinstance(password, str) or not 4 <= len(password) <= 128:
        raise RegistrationError('Use a password between 4 and 128 characters.')
    if len(name.encode('utf-16-le')) // 2 > 24:
        raise RegistrationError('Use a shorter username.')
    hashed = hash_password(password)
    connection = get_connection()
    try:
        row = connection.cursor().execute('''INSERT INTO customer
            (userid,password,isAdmin,isActive,authVersion)
            OUTPUT INSERTED.customerId,INSERTED.userid,INSERTED.password,
                   INSERTED.isActive,INSERTED.authVersion
            VALUES (?,?,0,1,1)''', name, hashed).fetchone()
        connection.commit()
        return row
    except IntegrityError:
        connection.rollback()
        raise RegistrationError('That username is taken. Sign in or choose another.') from None
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
