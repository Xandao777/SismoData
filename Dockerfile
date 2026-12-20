FROM prefecthq/prefect:3.7.6-python3.12
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY sismodata /app/sismodata
COPY deploy.py /app/deploy.py
COPY tests /app/tests

