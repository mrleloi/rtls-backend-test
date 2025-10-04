#!/bin/bash

echo "================================"
echo "RTLS Backend Demo"
echo "================================"
echo ""

if [ ! -d "venv" ]; then
    echo "Setting up environment..."
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
else
    source venv/bin/activate
fi

rm -f tag_data.db

echo "Starting Parser Server..."
python main.py &
PARSER_PID=$!
sleep 2

echo ""
echo "Starting API Server..."
uvicorn api:app --host 0.0.0.0 --port 8000 &
API_PID=$!
sleep 3

echo ""
echo "Starting Simulator..."
python tag_simulator.py &
SIMULATOR_PID=$!
sleep 2

echo ""
echo "================================"
echo "All services running:"
echo "  Parser: PID $PARSER_PID"
echo "  API: PID $API_PID (http://localhost:8000)"
echo "  Simulator: PID $SIMULATOR_PID"
echo "================================"
echo ""

sleep 5

echo "Testing API..."
echo ""

echo "1. Registering tags..."
curl -s -X POST http://localhost:8000/tags \
  -H "Content-Type: application/json" \
  -d '{"id": "fa451f0755d8", "description": "Worker A Helmet"}' | python3 -m json.tool

echo ""

curl -s -X POST http://localhost:8000/tags \
  -H "Content-Type: application/json" \
  -d '{"id": "ab123cd456ef", "description": "Worker B Badge"}' | python3 -m json.tool

echo ""

curl -s -X POST http://localhost:8000/tags \
  -H "Content-Type: application/json" \
  -d '{"id": "9f8e7d6c5b4a", "description": "Tool Cart Tag"}' | python3 -m json.tool

echo ""
echo ""
echo "2. Waiting for tag updates..."
sleep 5

echo ""
echo "3. Getting all tags..."
curl -s http://localhost:8000/tags | python3 -m json.tool

echo ""
echo ""
echo "4. Getting single tag..."
curl -s http://localhost:8000/tag/fa451f0755d8 | python3 -m json.tool

echo ""
echo ""
echo "5. Health check..."
curl -s http://localhost:8000/health | python3 -m json.tool

echo ""
echo ""
echo "================================"
echo "Demo complete!"
echo ""
echo "Services are still running."
echo "Press Ctrl+C to stop all services."
echo "================================"
echo ""

trap "echo ''; echo 'Stopping services...'; kill $PARSER_PID $API_PID $SIMULATOR_PID 2>/dev/null; exit 0" INT

wait