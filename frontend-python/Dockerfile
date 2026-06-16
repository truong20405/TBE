FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV FLET_HOST=0.0.0.0
ENV FLET_PORT=8550
ENV FLET_VIEW=web
EXPOSE 8550

CMD ["python", "main.py"]
