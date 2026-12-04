# Sử dụng bản Python gọn nhẹ tối ưu cho Linux/Raspberry Pi
FROM python:3.10-slim

# Thiết lập biến môi trường để Python chạy mượt hơn
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Tạo thư mục làm việc trong Container
WORKDIR /app

# Copy file requirements và cài đặt thư viện
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy toàn bộ mã nguồn vào Container
COPY . /app/

# Chạy server bằng gunicorn (tối ưu hơn runserver mặc định)
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "iot_core.wsgi:application"]