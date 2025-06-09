# Diploma worker

## Available Workers

### LLMWorker
- Uses Langchain with Ollama to access the Llama model
- Locally hosted, no API key required
- Requires Ollama to be installed and running (see https://ollama.com)

### RobotCommandProcessingWorker
- Exchange name: robot_command
- Translates natural language instructions into structured robot commands
- Designed for warehouse robots that move and manipulate objects
- Example: "Take the box from the hangar and bring it to storage" → sequence of robot actions

## Environment setup
- Install [Python 3.11](https://www.python.org/downloads/)
- Install dependencies with `pip install -r requirements.txt -r requirements-llm.txt`
- Install and run [Ollama](https://ollama.com)
- Pull the Llama model with `ollama pull llama3.1` (or any other model you want to use)
- Create a `.env` file in the `./listkit-worker-mock` directory and add the following:
  - add `RABBITMQ_URL=your_rabbitmq_url`
  - add `EXCHANGE_NAME=your_exchange_name` (use "robot_command" for the robot command processing worker)
  - add `OLLAMA_BASE_URL=http://localhost:11434` (default)
  - add `OLLAMA_MODEL=llama3.1` (or your preferred model)

- Start a RabbitMQ server `docker run -d --hostname my-rabbit --name some-rabbit -p 8080:15672 -p 5672:5672 rabbitmq:3-management`

## Running the app
Run `python3 main.py`

## Running tests
Run `pytest tests -v` from the root folder in repository
