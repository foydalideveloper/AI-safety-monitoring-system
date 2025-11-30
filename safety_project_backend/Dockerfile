# 1. Use an official lightweight Python image
FROM python:3.10-slim

# 2. Install system dependencies required for OpenCV (Computer Vision)
# OpenCV needs these system libraries to process images inside the container
# FIXED: Changed libgl1-mesa-glx to libgl1
RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# 3. Set the working directory inside the container
WORKDIR /app

# 4. Copy the requirements file first (for caching efficiency)
COPY requirements.txt .

# 5. Install Python libraries
RUN pip install --no-cache-dir -r requirements.txt

# 6. Copy the rest of your backend code into the container
COPY . .

# 7. Expose the port FastAPI runs on
EXPOSE 8000

# 8. The command to start the server
# --host 0.0.0.0 is CRITICAL. It allows access from outside the container.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]