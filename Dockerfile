FROM node:22-alpine AS assets
WORKDIR /src
COPY package.json package-lock.json tailwind.config.js ./
RUN npm ci
COPY app/templates ./app/templates
COPY app/static/src ./app/static/src
COPY app/static/js/app.js ./app/static/js/app.js
RUN npm run build

FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
RUN addgroup --system suno && adduser --system --ingroup suno suno
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=assets /src/app/static/css/app.css ./app/static/css/app.css
COPY --from=assets /src/app/static/js/call.bundle.js ./app/static/js/call.bundle.js
COPY --from=assets /src/app/static/js/call.bundle.js.map ./app/static/js/call.bundle.js.map
RUN chown -R suno:suno /app
USER suno
EXPOSE 5000
# Shell form so PORT expands: hosts like Render assign the port at runtime and
# a hardcoded bind makes the service unreachable. The timeout covers cold
# starts on serverless Postgres.
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT:-5000} --workers ${WEB_CONCURRENCY:-2} --threads 4 --timeout 120 run:app"]
