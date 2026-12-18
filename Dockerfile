FROM python:3.12-alpine
WORKDIR /app
COPY index.html ./index.html
COPY *.webp ./catalog/
RUN ls -l ./catalog/
CMD ["sh", "-c", "python -m http.server ${PORT:-8080} --bind 0.0.0.0"]
