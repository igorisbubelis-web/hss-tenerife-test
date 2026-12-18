FROM python:3.12-alpine
WORKDIR /app
COPY index.html hss-chat.js server.py ./
COPY *.webp ./catalog/
EXPOSE 8080
CMD ["python", "server.py"]
