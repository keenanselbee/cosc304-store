"""Shared SQL Server connection helper used by the store."""

import os
import pyodbc


def get_connection(database=None, *, autocommit=False):
    """Return a new pyodbc connection. The caller must close it.

    The local Docker SQL host is cosc304_sqlserver; production sets DB_HOST.
    Trust the server certificate only on the private Docker database network.
    """
    host = os.getenv("DB_HOST", "cosc304_sqlserver")
    user = os.getenv("DB_USER", "sa")
    password = os.getenv("DB_PASSWORD", "304#sa#pw")
    # Keyword arguments avoid ODBC connection-string escaping issues.
    return pyodbc.connect(
        driver="ODBC Driver 18 for SQL Server",
        server=host,
        database=database or os.getenv("DB_NAME", "orders"),
        uid=user,
        pwd=password,
        Encrypt="yes",
        TrustServerCertificate="yes",
        timeout=10,
        autocommit=autocommit,
    )
