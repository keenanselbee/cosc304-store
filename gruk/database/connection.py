"""Shared SQL Server connection helper used by the store."""

import os
from threading import BoundedSemaphore
import pyodbc

# ODBC 3.8 SQL_ATTR_RESET_CONNECTION / SQL_RESET_CONNECTION_YES (sqlext.h).
# pyodbc exposes set_attr but does not export these two constants.
SQL_ATTR_RESET_CONNECTION = 116
SQL_RESET_CONNECTION_YES = 1

# Limit concurrent driver checkout/reset, not open connections or transactions.
# A cold classroom burst otherwise starts dozens of TLS logins together, delaying
# both polling and the counter slots. Two web workers admit eight checkouts.
_checkout_slots = BoundedSemaphore(4)


def close_connection(connection, cursor=None):
    """Release a retained statement before returning its connection to the pool.

    Closing the connection with a live cursor leaks native ODBC statement memory.
    Still close the connection if cursor cleanup fails, including error paths.
    """
    try:
        if cursor is not None:
            cursor.close()
    finally:
        if connection is not None:
            connection.close()


def get_connection(database=None, *, autocommit=False):
    """Return an isolated pyodbc handle. The caller must close it.

    The local Docker SQL host is cosc304_sqlserver; production sets DB_HOST.
    Trust the server certificate only on the private Docker database network.
    """
    if not _checkout_slots.acquire(timeout=3):
        raise TimeoutError('SQL connection checkout unavailable')
    try:
        return _open_connection(database, autocommit=autocommit)
    finally:
        _checkout_slots.release()


def _open_connection(database=None, *, autocommit=False):
    host = os.getenv("DB_HOST", "cosc304_sqlserver")
    user = os.getenv("DB_USER", "sa")
    password = os.getenv("DB_PASSWORD", "304#sa#pw")
    # Keyword arguments avoid ODBC connection-string escaping issues.
    connection = pyodbc.connect(
        driver="ODBC Driver 18 for SQL Server",
        server=host,
        database=database or os.getenv("DB_NAME", "orders"),
        uid=user,
        pwd=password,
        Encrypt="yes",
        TrustServerCertificate="yes",
        timeout=10,
        # Reset before entering manual transaction mode, including a process's
        # first cold connection. ODBC cannot change isolation in a transaction.
        autocommit=True,
    )
    try:
        # unixODBC may reuse the underlying SQL session. Clear temporary tables,
        # context and SET options before handing it to another request. Reset
        # does not restore isolation, so set that through the ODBC API as well.
        connection.set_attr(SQL_ATTR_RESET_CONNECTION, SQL_RESET_CONNECTION_YES)
        connection.set_attr(pyodbc.SQL_ATTR_TXN_ISOLATION, pyodbc.SQL_TXN_READ_COMMITTED)
        connection.autocommit = autocommit
        return connection
    except Exception:
        connection.close()
        raise
