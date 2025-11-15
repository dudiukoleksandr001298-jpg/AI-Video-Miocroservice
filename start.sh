#!/bin/sh
# Startup script for AI Video Microservice
# Runs both Flask API and Kafka Consumer

echo "============================================"
echo "AI VIDEO MICROSERVICE STARTING"
echo "============================================"
echo "Starting Flask API on port 5026..."
python app.py &
FLASK_PID=$!

echo "Waiting 5 seconds for Flask to initialize..."
sleep 5

echo "Starting Kafka Consumer..."
python kafka_consumer.py &
KAFKA_PID=$!

echo "============================================"
echo "Both services started successfully!"
echo "  Flask API PID: $FLASK_PID"
echo "  Kafka Consumer PID: $KAFKA_PID"
echo "============================================"

# Wait for both processes
wait
