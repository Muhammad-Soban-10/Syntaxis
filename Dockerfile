FROM python:3.12-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt "psycopg[binary]==3.3.10" && adduser -D -u 10001 pm && mkdir .runtime && chown pm .runtime
COPY desk desk
COPY public public
COPY templates templates
COPY manage.py run.py ./
USER pm
CMD ["python","run.py","--container"]
