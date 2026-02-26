# Use a lightweight official Python image
FROM python:3.11-slim
 
# Set the working directory inside the container
WORKDIR /app
 
# Install dependencies first (leverages Docker cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
 
# Copy the rest of the application code
COPY . .
 
# Expose the ports for both services
EXPOSE 8000 8501