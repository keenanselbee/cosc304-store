"""Private administrator configuration and transactional account provisioning."""
import os

from gruk.security.passwords import hash_password, verify_password


def gruk_password():
    value = os.getenv('GRUK_PASSWORD', '')
    if not 10 <= len(value) <= 128 or value.lower().startswith(('replace', 'change', 'example')):
        raise ValueError('Set a private GRUK_PASSWORD with 10 to 128 characters')
    return value


def prepare_account(cursor, username, password, administrator):
    """Caller owns the transaction. Only changed credentials revoke old sessions."""
    rows = list(cursor.execute(
        'SELECT customerId,password,isAdmin,isActive FROM customer WHERE userid=?', username))
    if len(rows) != 1:
        raise ValueError(f'Expected one {username} account; no account changes saved')
    customer_id, stored, admin, active = rows[0]
    if admin != administrator or not active or not verify_password(stored, password):
        cursor.execute('''UPDATE customer SET password=?,isAdmin=?,isActive=1,
            authVersion=authVersion+1 WHERE customerId=?''',
            [hash_password(password), administrator, customer_id])
    return customer_id
