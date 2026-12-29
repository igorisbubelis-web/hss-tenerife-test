FROM python:3.12-alpine
WORKDIR /app
COPY index.html hss-chat.js server.py staging_server.py ./
COPY catalog ./catalog
COPY brand ./brand
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "staging_server.py"]
