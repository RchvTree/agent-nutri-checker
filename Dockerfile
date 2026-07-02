FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

ENV PUBLIC_DATA_API_KEY="9772cca18fe4f9afdb2ca36db26d9284ff95fc10d4a0ec7fbc4a5b332179f3eb"

EXPOSE 8000
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]