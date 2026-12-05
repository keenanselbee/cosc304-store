# Shared app image; production Compose overrides the local teaching command.
FROM python:3.12-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

WORKDIR /app

# Debian 13 supplies unixODBC 2.3.12, avoiding 2.3.11's pooled-connection leak.
# Install the Microsoft SQL Server ODBC driver and its Kerberos dependency.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl unixodbc libgssapi-krb5-2 && \
    curl -fsSL https://packages.microsoft.com/config/debian/13/packages-microsoft-prod.deb \
        -o /tmp/packages-microsoft-prod.deb && \
    dpkg -i /tmp/packages-microsoft-prod.deb && \
    rm /tmp/packages-microsoft-prod.deb && \
    apt-get update && \
    ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 && \
    rm -rf /var/lib/apt/lists/*

# Reuse SQL sessions for classroom polling. get_connection resets session state
# and isolation before every checkout; callers still commit/rollback and close.
RUN python -c "import configparser; p='/etc/odbcinst.ini'; c=configparser.ConfigParser(); c.optionxform=str; c.read(p); c['ODBC']={'Pooling':'Yes'}; c['ODBC Driver 18 for SQL Server']['CPTimeout']='600'; f=open(p,'w'); c.write(f); f.close()"

COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements.lock && pip check
COPY . .
RUN python -m gruk.auction.deeds
RUN mkdir -p /var/cache/gruk-deeds && chown 10001:10001 /var/cache/gruk-deeds

CMD ["sh", "-c", "python -m gruk.database.setup && exec python app.py"]
