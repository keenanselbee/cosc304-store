# Shared app image; production Compose overrides the local teaching command.
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

WORKDIR /app

# Install the Microsoft SQL Server ODBC driver for pyodbc (Debian 12).
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl unixodbc && \
    curl -fsSL https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb \
        -o /tmp/packages-microsoft-prod.deb && \
    dpkg -i /tmp/packages-microsoft-prod.deb && \
    rm /tmp/packages-microsoft-prod.deb && \
    apt-get update && \
    ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements.lock && pip check
COPY . .

CMD ["sh", "-c", "python -m gruk.database.setup && exec python app.py"]
