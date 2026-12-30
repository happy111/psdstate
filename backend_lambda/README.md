# PSD Workflow API

A FastAPI-based backend service for managing workflow spaces, users, sessions, and steps. This project is designed as a serverless Lambda application with AWS DynamoDB and S3 integration.

## Overview

PSD (Project State Documentation) Workflow API is a scalable, event-driven backend service that manages complex workflow states and user interactions. It's built with FastAPI and deployed on AWS Lambda using the Mangum ASGI adapter.

**Technology Stack:**
- **Framework:** FastAPI (async web framework)
- **Runtime:** AWS Lambda + Mangum (ASGI adapter)
- **Database:** AWS DynamoDB
- **Storage:** AWS S3
- **Python:** 3.13+

## Project Structure

```
psd/
├── backend_lambda/              # AWS Lambda deployment package
│   ├── app.py                  # FastAPI application factory
│   ├── handler.py              # AWS Lambda entry point
│   ├── conftest.py             # Shared pytest fixtures
│   ├── pytest.ini              # Backend pytest configuration
│   ├── src/
│   │   ├── core/                # Core application infrastructure
│   │   ├── repository/          # Data access layer
│   │   ├── routes/              # API endpoints
│   │   ├── schemas/             # Request/response schemas
│   │   ├── services/            # Business logic layer
│   │   └── __init__.py
│   └── tests/                   # Test suite
│       ├── unit/                # Unit tests
│       └── integration/         # Integration tests
├── pyproject.toml               # Project dependencies and metadata
├── uv.lock                      # Lock file for reproducible builds
├── README.md                    # This file
└── main.py                      # Local development entry point
```

## Module Documentation

### 1. **Core Module** (`src/core/`)
Central infrastructure and configuration for the application.

| File | Responsibility |
|------|-----------------|
| `config.py` | Environment variables and application settings management |
| `database.py` | DynamoDB client initialization and configuration |
| `exceptions.py` | Custom application-specific exceptions |
| `exception_handlers.py` | HTTP exception response formatting |
| `identity.py` | Authentication, authorization, and demo user management |
| `logger.py` | Logging configuration and setup |

**Usage Example:**
```python
from src.core.config import settings
from src.core.logger import get_logger

logger = get_logger(__name__)
db_region = settings.aws_region
```

---

### 2. **Models Module** (`src/models/`)
Pydantic data models representing core domain entities.

| File | Model | Purpose |
|------|-------|---------|
| `user.py` | User | User identity and profile information |
| `space.py` | Space | Workspace/project container |
| `session.py` | Session | User session context and metadata |
| `step.py` | Step | Individual workflow step |
| `job.py` | Job | Async job tracking and execution |

**Key Characteristics:**
- Strongly typed with Pydantic v2
- Serializable to JSON
- Include validation and field constraints

**Example Model:**
```python
# models/space.py
from pydantic import BaseModel, Field
from datetime import datetime

class Space(BaseModel):
    id: str = Field(..., description="Unique space identifier")
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    owner_id: str
    created_at: datetime
    updated_at: datetime
    is_active: bool = True
```

---

### 3. **Repository Module** (`src/repository/`)
Data access layer providing abstraction over AWS services.

| File | Purpose |
|------|---------|
| `dynamo.py` | Low-level DynamoDB operations (CRUD) |
| `s3.py` | S3 object storage operations |
| `spaces.py` | Space-specific DynamoDB queries and operations |
| `transactions.py` | Multi-item atomic transactions |

**Design Pattern:** Repository pattern isolates data access logic from business logic.

**Example Usage:**
```python
from src.repository.spaces import SpaceRepository

repo = SpaceRepository()
spaces = await repo.get_spaces_by_owner(owner_id="user123")
```

---

### 4. **Services Module** (`src/services/`)
Business logic layer implementing domain operations.

| File | Responsibility |
|------|-----------------|
| `users.py` | User management, profile operations, authentication |
| `spaces.py` | Space lifecycle, member management, permissions |

**Design Pattern:** Services encapsulate business rules and coordinate repository calls.

**Example:**
```python
from src.services.spaces import SpaceService

service = SpaceService(repository=repo)
space = await service.create_space(
    name="My Workflow",
    owner_id="user123"
)
```

---

### 5. **Flow Module** (`src/flow/`)
Workflow state management and flow orchestration.

| File | Purpose |
|------|---------|
| `definitions.py` | Flow state definitions and valid transitions |
| `service.py` | Flow state calculations and state machine logic |
| `snapshot.py` | Flow state snapshot model for versioning and audit trails |

**State Transitions:**
```
DRAFT → ACTIVE → IN_PROGRESS → COMPLETED
     ↘ CANCELLED ↙
```

---

### 6. **Schemas Module** (`src/schemas/`)
Request/response validation using Pydantic models.

| File | Contents |
|------|----------|
| `users.py` | User request/response schemas |
| `spaces.py` | Space request/response schemas |
| `state.py` | Flow state schemas |

**Usage:**
```python
from src.schemas.spaces import CreateSpaceRequest, SpaceResponse

@app.post("/spaces", response_model=SpaceResponse)
async def create_space(request: CreateSpaceRequest):
    # Request is auto-validated by Pydantic
    pass
```

---

### 7. **Routes Module** (`src/routes/`)
FastAPI route handlers and endpoints.

| File | Endpoints | Methods |
|------|-----------|---------|
| `health.py` | `/health` | GET (liveness check) |
| `users.py` | `/api/me` | GET, PUT (current user operations) |
| `spaces.py` | `/api/spaces` | GET, POST, PUT, DELETE (space CRUD) |
| `steps.py` | `/api/spaces/{id}/steps` | GET, POST (step operations) |

**Endpoint Structure:**
```python
# routes/spaces.py
from fastapi import APIRouter, HTTPException
from src.schemas.spaces import CreateSpaceRequest, SpaceResponse

router = APIRouter(prefix="/api/spaces", tags=["spaces"])

@router.get("/", response_model=list[SpaceResponse])
async def list_spaces(skip: int = 0, limit: int = 10):
    """List all spaces for current user."""
    pass

@router.post("/", response_model=SpaceResponse, status_code=201)
async def create_space(request: CreateSpaceRequest):
    """Create a new space."""
    pass
```

---

### 8. **Agents Module** (`src/agents/`)
AI agent coordination and orchestration.

**Purpose:**
- Coordinate multiple AI agents for workflow tasks
- Manage agent lifecycle and execution state
- Handle agent-to-agent communication
- Track agent progress and results

**Key Components:**
- Agent factory and initialization
- Agent message routing
- Result aggregation

---

### 9. **Conversation Module** (`src/conversation/`)
Conversation management and context handling.

**Purpose:**
- Maintain conversation history between user and agents
- Manage conversation context across workflow steps
- Store and retrieve conversation state from DynamoDB
- Support multi-turn interactions

**Key Operations:**
- Create new conversations
- Append messages to conversations
- Retrieve conversation history
- Clear conversation context

---

## API Design Patterns

### 1. Authentication
- Implemented in `src/core/identity.py`
- Supports demo users for development/testing
- Production uses AWS IAM or custom JWT
- Middleware validates requests

### 2. Response Format
All endpoints return consistent JSON responses:

```json
{
  "success": true,
  "data": {
    "id": "space-123",
    "name": "My Workflow",
    "created_at": "2026-12-28T10:00:00Z"
  },
  "error": null
}
```

### 3. Error Handling
- Centralized in `src/core/exception_handlers.py`
- HTTP status codes mapped to business exceptions
- Detailed error messages with error codes
- Structured error responses

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "SPACE_NOT_FOUND",
    "message": "Space with id 'space-123' not found",
    "details": {}
  }
}
```

### 4. Pagination
- Cursor-based pagination for list endpoints
- Request: `?cursor=abc123&limit=10`
- Response includes next cursor for continuation

---

## Development Setup

### Prerequisites
- Python 3.13+
- `uv` package manager (or pip)
- AWS credentials configured locally
- DynamoDB Local (optional, for testing)

### Installation

```bash
# Using uv (recommended)
uv sync

# Or using pip
pip install -e .
```

### Running Locally

From the `psd` project root:

```bash
uv run uvicorn app:app --app-dir backend_lambda --reload --port 8000
```

### Environment Variables

Create a `.env` file in the project root:

```env
# AWS Configuration
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=<your-key>
AWS_SECRET_ACCESS_KEY=<your-secret>

# DynamoDB
DYNAMODB_ENDPOINT=http://localhost:8000  # For local DynamoDB
DYNAMODB_TABLE_PREFIX=psd_dev_

# Application
LOG_LEVEL=INFO
DEBUG=false
API_VERSION=0.1.0
```

---

## Testing Strategy

### Unit Tests
Test individual components in isolation.

```bash
pytest tests/unit/ -v
```

**Coverage:**
- Models validation
- Schema validation
- Business logic (services)
- Utility functions

### Integration Tests
Test interactions between components and AWS services.

```bash
pytest tests/integration/ -v
```

**Coverage:**
- Repository operations with DynamoDB
- Service workflows
- API endpoints
- End-to-end flows

### Running All Tests
```bash
pytest tests/ -v --cov=backend_lambda/src/ --cov-report=html
```

---

## Deployment to AWS Lambda

### Prerequisites
- AWS CLI configured
- IAM role with Lambda, DynamoDB, and S3 permissions

### Deployment Steps

1. **Build Deployment Package:**
```bash
zip -r deployment.zip backend_lambda/src/ requirements.txt
```

2. **Update Lambda Function:**
```bash
aws lambda update-function-code \
  --function-name psd-api \
  --zip-file fileb://deployment.zip \
  --region us-east-1
```

3. **Configure Lambda:**
```bash
aws lambda update-function-configuration \
  --function-name psd-api \
  --handler backend_lambda.src.app.handler \
  --runtime python3.13 \
  --timeout 30 \
  --memory-size 512 \
  --environment Variables="{AWS_REGION=us-east-1,LOG_LEVEL=INFO}"
```

4. **Deploy via CloudFormation (recommended):**
```bash
aws cloudformation deploy \
  --template-file infrastructure/lambda.yaml \
  --stack-name psd-api-stack \
  --capabilities CAPABILITY_NAMED_IAM
```

### Lambda Configuration
- **Handler:** `backend_lambda.src.app.handler`
- **Runtime:** `python3.13`
- **Timeout:** 30 seconds
- **Memory:** 512 MB (adjust based on load)
- **Environment Variables:** See `.env` section

---

## Configuration Management

### Settings Hierarchy (Priority Order)
1. Environment variables (highest)
2. `.env` file (local development)
3. Default values in `src/core/config.py`

### Key Settings
| Setting | Purpose | Default |
|---------|---------|---------|
| `AWS_REGION` | AWS region for services | us-east-1 |
| `DYNAMODB_ENDPOINT` | DynamoDB service endpoint | AWS DynamoDB |
| `LOG_LEVEL` | Logging verbosity | INFO |
| `DEBUG` | Debug mode toggle | false |
| `API_VERSION` | API version string | 0.1.0 |

---

## Domain Workflows

### Space Management Workflow
```
1. Create Space → Owner assigned
2. Add Members → Invite collaborators
3. Define Steps → Create workflow steps
4. Execute Steps → Run workflow
5. Complete → Archive space
```

### Step Execution Workflow
```
1. Create Step → Define step details
2. Assign → Assign to user/agent
3. Start → Begin execution
4. Process → Perform work
5. Complete → Mark as done
6. Notify → Alert interested parties
```

### Conversation Flow
```
1. User Message → Input from user
2. Agent Processing → AI processes request
3. Agent Response → Response generated
4. Store Context → Save conversation history
5. Ready for Next Turn → Continue workflow
```

---

## Monitoring & Logging

### Log Levels
- **DEBUG:** Detailed diagnostic information (development only)
- **INFO:** General informational messages (normal operation)
- **WARNING:** Warning messages for potential issues
- **ERROR:** Error messages for failed operations
- **CRITICAL:** Critical errors requiring immediate attention

### CloudWatch Integration
When deployed to Lambda, logs are automatically sent to AWS CloudWatch.

**View Logs:**
```bash
aws logs tail /aws/lambda/psd-api --follow
```

### Metrics to Monitor
- API response times
- Error rates
- DynamoDB throughput
- Lambda duration and memory usage
- Conversation processing time

---

## Performance Optimization

### Database Performance
- **Indexes:** Use Global Secondary Indexes (GSIs) for queries
- **Partition Key:** Design for even data distribution
- **On-Demand:** Consider on-demand pricing for variable workloads

### Application Performance
- **Connection Pooling:** Boto3 handles automatically
- **Caching:** Implement Redis for frequent queries
- **Pagination:** Always use pagination for large result sets
- **Async Operations:** Leverage FastAPI's async capabilities

### Lambda Optimization
- Optimize package size (use Lambda layers)
- Increase memory for faster CPU
- Use provisioned concurrency for predictable loads
- Monitor cold start times

---

## Security Best Practices

1. **Secrets Management**
   - Store secrets in AWS Secrets Manager
   - Never commit credentials to repository

2. **IAM & Access Control**
   - Use IAM roles for Lambda execution
   - Principle of least privilege for permissions

3. **Data Security**
   - Enable DynamoDB encryption at rest
   - Use VPC endpoints for AWS service access
   - Implement field-level encryption for sensitive data

4. **API Security**
   - Validate all inputs with Pydantic schemas
   - Implement rate limiting
   - Use HTTPS for all communications
   - Add CORS headers appropriately

5. **Code Security**
   - Regular dependency scanning for CVEs
   - Code review before deployment
   - Avoid eval() and dynamic code execution

---

## Troubleshooting Guide

### Common Issues & Solutions

**Issue: DynamoDB Connection Failed**
```
Error: Unable to connect to DynamoDB
Solution:
- Verify AWS_REGION environment variable
- Check AWS credentials configuration
- Ensure DynamoDB service is accessible
- For local testing, verify DynamoDB Local is running
```

**Issue: 500 Internal Server Error**
```
Error: Internal server error
Solution:
- Check CloudWatch logs for detailed error
- Verify table structure matches expected schema
- Check all required environment variables are set
- Review Lambda memory allocation
```

**Issue: Validation Error on Request**
```
Error: Validation error for field 'x'
Solution:
- Review schema definition in src/schemas/
- Check request payload matches schema
- Review Pydantic validation rules
- Use API documentation to verify payload format
```

**Issue: Lambda Timeout**
```
Error: Task timed out after 30 seconds
Solution:
- Increase Lambda timeout setting
- Optimize database queries
- Implement pagination for large queries
- Consider using Step Functions for long-running tasks
```

---

## Contributing Guidelines

### Code Style
- Follow PEP 8 guidelines
- Use type hints for all functions and variables
- Document complex business logic with docstrings
- Keep functions small and focused

### Git Workflow
1. Create feature branch: `git checkout -b feature/description`
2. Make changes with descriptive commit messages
3. Run tests: `pytest tests/`
4. Submit pull request for review
5. Merge after approval

### Commit Message Format
```
[Feature|Fix|Docs] Brief description

Detailed explanation of changes:
- What was changed
- Why it was changed
- Any implications

Fixes #123
```

---

## Project Roadmap

**Current Version:** 0.1.0 (MVP)

### Planned Features
- [ ] WebSocket support for real-time updates
- [ ] Caching layer with Redis
- [ ] Advanced search with Elasticsearch
- [ ] Multi-tenant workspace support
- [ ] GraphQL API endpoint
- [ ] Mobile app backend optimization
- [ ] Webhook support for integrations
- [ ] Advanced audit logging
- [ ] Role-based access control (RBAC)
- [ ] API versioning strategy

---

## Resources & References

### Documentation
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [AWS Lambda Documentation](https://docs.aws.amazon.com/lambda/)
- [DynamoDB Developer Guide](https://docs.aws.amazon.com/dynamodb/)
- [Pydantic v2 Documentation](https://docs.pydantic.dev/)

### Related Projects
- Mangum: ASGI adapter for AWS Lambda
- Uvicorn: ASGI server for local development
- Boto3: AWS SDK for Python

---

## Support & Contact

For issues, questions, or feature requests:
1. Check existing GitHub issues
2. Create a new issue with detailed description
3. Submit pull requests for contributions

---

## License

[Add your license here - e.g., MIT, Apache 2.0]

---

**Last Updated:** December 28, 2026  
**Maintained By:** Development Team  
**Version:** 0.1.0


*****************


# PSD Workflow API

A serverless backend application built using FastAPI, AWS Lambda, DynamoDB, Amazon S3 and Amazon Bedrock AgentCore.

## Technology Stack

- Python 3.12 (recommended)
- FastAPI
- AWS Lambda
- Mangum
- Uvicorn
- Pydantic
- Boto3
- Pytest

## Architecture

The application supports two execution environments:

- Local development using Uvicorn.
- AWS Lambda execution using Mangum and API Gateway.

The standard API and streaming API will run on separate Lambda functions.

## Module 1: Project Setup

### Completed Components

- FastAPI application factory.
- AWS Lambda handler.
- Runtime and development dependency management.
- Pytest configuration.
- Application and Lambda handler tests.
- Git ignore configuration.

### Local Setup

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

### Run the Application

Run the following command from the backend_lambda directory:

```bash
python -m uvicorn app:app --reload
```

### API Documentation

- Swagger: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- OpenAPI: http://127.0.0.1:8000/openapi.json

### Health

`GET /api/health` is public and returns the API status and the configured
bucket without contacting external services. Agent and storage connectivity,
extraction availability, and model values are `null` when not checked.

Locally, `GET /api/health?deep=true` also checks the configured backend
DynamoDB table with a read. A failed check returns `ok: false` and a storage
error. Deep health is disabled outside the local environment. Agent and
extraction checks are not implemented yet.

### Run Unit Tests

```bash
python -m pytest tests/unit/ -v
```

### Lambda Entry Point

The standard Lambda handler is:

```text
src.handler.handler
```

The deployment package must contain the src package and runtime dependencies at the appropriate package root.

### Design Principles

- Application factory pattern.
- Stateless Lambda execution.
- Consistent absolute imports.
- Separation of runtime and development dependencies.
- Independent application tests.
- No deployed startup or background processing.

### Current Limitations

Authentication, configuration validation, DynamoDB connectivity and business APIs are not implemented in this foundation module.

This module is intended for local development and testing, not production deployment.

## Development Roadmap

- [x] Module 1: Project Setup
- [ ] Module 2: Configuration Management
- [ ] Module 3: Structured Logging
- [ ] Module 4: Request Context and Middleware
- [ ] Module 5: Exception Handling
- [ ] Module 6: DynamoDB Connection
- [ ] Module 7: Health API
- [ ] Authentication and Authorization
- [ ] Space Management
- [ ] Evidence Management
- [ ] AI Agents and Streaming
- [ ] Gates and Decisions
- [ ] Reference Library
- [ ] Production Deployment


***********************

## Module 2: Configuration Management

The application uses Pydantic Settings to manage environment-specific configuration.

### Features

- Environment-based configuration.
- Local demo and Microsoft Entra authentication modes.
- AWS DynamoDB, S3 and AgentCore configuration.
- Immutable settings.
- Cached configuration using lru_cache.
- Environment and field validation.
- Lambda deployment configuration safeguards.

### Configuration Setup

Copy the example configuration file:

```bash
cp .env.example .env
```

Update the environment variables according to the development environment.

### Supported Environments

- local
- dev
- qa
- staging
- prod

### Authentication Modes

| Mode | Description |
|---|---|
| demo | Local development using demo users |
| entra | Microsoft Entra ID authentication |

Demo authentication is permitted only in the local environment.

Actual Entra token validation will be implemented in the authentication modules.

### Local Development with AWS DynamoDB

```env
PSD_ENVIRONMENT=local
PSD_AUTH_MODE=demo
PSD_AWS_REGION=us-east-1
PSD_BACKEND_STATE_TABLE_NAME=psd-dev-backend-state
PSD_DYNAMODB_ENDPOINT_URL=
```

Use the actual AWS resource region and an approved AWS credential provider.

### Local DynamoDB

```env
PSD_ENVIRONMENT=local
PSD_AUTH_MODE=demo
PSD_DYNAMODB_ENDPOINT_URL=http://localhost:8000
```

If DynamoDB Local uses port 8000, start FastAPI on another port from the project root:

```bash
uv run uvicorn app:app --app-dir backend_lambda --reload --port 8080
```

### AWS Lambda Configuration

```env
PSD_ENVIRONMENT=dev
PSD_AUTH_MODE=entra
PSD_LOG_LEVEL=INFO
```

Deployed Lambda requires a non-local environment and Entra authentication.

AWS resource names and ARNs should be injected through deployment infrastructure. The Lambda execution role provides AWS permissions.

Do not package the local .env file or hardcode AWS credentials.

### Accessing Configuration

```python
from src.core.config import get_settings

settings = get_settings()

print(settings.environment)
print(settings.auth_mode)
```

The settings object is immutable and cached within each Python process.

### Run Configuration Tests

```bash
python -m pytest tests/unit/test_config.py -v
```

### Run All Unit Tests

```bash
python -m pytest tests/unit/ -v
```

### Design Principles

- Configuration is separate from business logic.
- Authentication mode is independent of database connectivity.
- Configuration is validated before use.
- Demo authentication is not permitted in deployed environments.
- AWS-managed DynamoDB uses the standard AWS service endpoint.
- Local configuration files must not contain committed credentials.
- Workflow limits must follow approved project specifications.

### Current Limitations

DynamoDB connectivity, Entra authentication, S3 operations and AgentCore integration will be implemented in later modules.

Review deadlines, stop grace periods and upload size limits require approved configuration values before their respective features are enabled.


********************


## Module 3: Structured Logging

The application uses Python's built-in logging library with a custom JSON formatter.

### Features

- Structured JSON logging.
- Environment-based logging levels.
- UTC timestamps.
- Module-specific logger names.
- Request context using ContextVar.
- Approved logging metadata fields.
- Duplicate handler prevention.
- AWS CloudWatch compatibility.
- Secure logging practices.

### Logging Configuration

Configure the logging level in the root .env file.

For local development:

```env
PSD_LOG_LEVEL=DEBUG
```

For deployed environments:

```env
PSD_LOG_LEVEL=INFO
```

Supported levels:

- DEBUG
- INFO
- WARNING
- ERROR
- CRITICAL

### Using the Logger

```python
from src.core.logger import get_logger

logger = get_logger(__name__)

logger.info("Operation completed")
```

### Structured Metadata

```python
logger.info(
    "Request completed",
    extra={
        "method": "GET",
        "route": "/api/spaces",
        "status_code": 200,
        "duration_ms": 25.5,
    },
)
```

### Example JSON Log

```json
{
    "timestamp": "2026-12-29T10:30:00+00:00",
    "level": "INFO",
    "logger": "src.routes.spaces",
    "request_id": "req-101",
    "message": "Request completed",
    "method": "GET",
    "route": "/api/spaces",
    "status_code": 200,
    "duration_ms": 25.5
}
```

### Logger Architecture

The src logger is the parent logger for application modules.

Logging is configured in the FastAPI application factory using the log level from application settings.

Application logs are formatted as JSON and written to standard output using StreamHandler.

The root logger and third-party library logging configurations are not modified.

### AWS CloudWatch Integration

AWS Lambda captures standard output and forwards application logs to CloudWatch Logs when the execution role has the required permissions.

The Lambda execution role must have appropriate CloudWatch Logs permissions.

Application logs can be queried using CloudWatch Logs Insights.

Example:

```sql
fields @timestamp, request_id, level, message
| filter level = "ERROR"
| sort @timestamp desc
| limit 50
```

Log retention and access permissions must follow organizational policies.

### Security Guidelines

Do not log:

- Authentication tokens.
- AWS credentials.
- Raw request or response bodies.
- Agent prompts and conversation content.
- Uploaded evidence or document content.
- Presigned S3 URLs.
- Sensitive user information.

Use fixed diagnostic messages and approved operational metadata.

The JSON field allowlist does not automatically redact sensitive values from messages.

### Run Logging Tests

```bash
python -m pytest tests/unit/test_logger.py -v
```

### Run All Unit Tests

```bash
python -m pytest tests/unit/ -v
```

### Current Limitations

Automatic request ID generation, HTTP request duration measurement and request-response logging will be implemented in Module 4.

Centralized exception handling will be implemented in Module 5.

CloudWatch integration will be verified during AWS deployment.


***************

## Module 4: Request Context and Middleware

The application uses pure ASGI middleware to manage request context, request correlation and HTTP execution metrics.

### Features

- Server-generated UUID request IDs.
- ContextVar integration.
- Request state integration.
- X-Request-ID response header.
- API execution duration in milliseconds.
- Structured HTTP request logging.
- Content-free route logging.
- Concurrent request isolation.
- Context cleanup after request completion.
- Response message forwarding without body buffering.

### Middleware Location

```text
src/core/middleware.py
```

### Middleware Registration

The middleware is registered inside the FastAPI application factory.

```python
app.add_middleware(
    RequestContextMiddleware
)
```

### Request Context

Each HTTP request receives a unique request ID.

The request ID is available through:

```python
request.state.request_id
```

And through the logging context:

```python
request_id_var.get()
```

The previous ContextVar value is restored when request processing completes.

### Example Response Header

```http
X-Request-ID: 550e8400-e29b-41d4-a716-446655440000
```

### Example Structured Log

```json
{
    "timestamp": "2026-12-29T10:30:00+00:00",
    "level": "INFO",
    "logger": "src.core.middleware",
    "request_id": "550e8400-e29b-41d4-a716-446655440000",
    "message": "Request completed",
    "method": "GET",
    "route": "/openapi.json",
    "status_code": 200,
    "duration_ms": 2.35
}
```

### Logging Policy

- INFO: Successful requests and redirects.
- WARNING: Client errors.
- ERROR: Server errors and unexpected exceptions.

Only approved operational metadata is logged.

Raw URLs, query strings, request bodies, response bodies, authentication tokens and sensitive business content must not be logged.

### Run Locally

From the project root:

```bash
uv run uvicorn app:app --app-dir backend_lambda --reload --no-access-log
```

### Test Request Headers

```bash
curl -i http://127.0.0.1:8000/openapi.json
```

### Run Middleware Tests

```bash
python -m pytest tests/unit/test_middleware.py -v
```

### Run All Unit Tests

```bash
python -m pytest tests/unit/ -v
```

### AWS CloudWatch

Application logs can be correlated using the request ID.

```sql
fields @timestamp, level, logger, message
| filter request_id = "your-request-id"
| sort @timestamp asc
```

### Design Principles

- Request-specific state must not be stored in shared middleware instance variables.
- Request context must be restored after success or failure.
- Middleware must not contain business logic.
- Response bodies must not be consumed for logging.
- Authentication remains the responsibility of the identity layer and API Gateway.
- No background tasks are created by middleware.

### Current Limitations

Centralized exception handling and request ID headers on outer-generated unexpected 500 responses will be implemented in Module 5.

Requests rejected by API Gateway before Lambda invocation are outside the application middleware.

Browser access to X-Request-ID across origins requires appropriate CORS exposure configuration.

Streaming-specific middleware behavior and AWS response streaming will be verified in the streaming API module.


************

## Module 5: Centralized Exception Handling

The application uses centralized exception handlers to convert business errors, AWS client errors and unexpected exceptions into consistent HTTP responses.

### Files

```text
src/core/
├── exceptions.py
└── exception_handlers.py

tests/unit/
├── test_exceptions.py
└── test_exception_handlers.py
```

### Features

- Custom FlowError exception.
- Centralized FastAPI exception handlers.
- Consistent API error response formats.
- DynamoDB conditional failure mapping.
- Request ID integration.
- Secure unexpected-error responses.
- Preservation of default FastAPI request validation.
- Unit tests without AWS dependencies.

### Business Exceptions

Use FlowError for expected business failures.

```python
from src.core.exceptions import FlowError

raise FlowError(
    404,
    "No space with that id",
)
```

Response:

```json
{
    "detail": "No space with that id"
}
```

### Preflight and Gate Validation

```python
raise FlowError(
    422,
    "Add the required evidence.",
    missing=["evidence"],
)
```

Response:

```json
{
    "detail": {
        "message": "Add the required evidence.",
        "missing": ["evidence"]
    }
}
```

### Exception Registration

Exception handlers are registered in the FastAPI application factory.

```python
register_exception_handlers(app)
```

Registered exception types:

- FlowError
- botocore.exceptions.ClientError
- Exception

Default FastAPI HTTPException and request validation handlers remain enabled.

### DynamoDB Error Mapping

ConditionalCheckFailedException is mapped to HTTP 409.

TransactionCanceledException is mapped to HTTP 409 when its cancellation reasons include ConditionalCheckFailed.

Other unexpected AWS client errors return HTTP 500.

Repository-specific conflict messages must be used when the failed business condition is known. Multi-item transaction cancellation reasons must be matched to their corresponding transaction items.

### Unexpected Errors

Unexpected exceptions return HTTP 500.

```json
{
    "detail": "Something went wrong on our side. Try again."
}
```

Internal exception messages and AWS error details must not be exposed to the client.

### Request ID

Error responses include the request ID generated by request middleware when available.

```http
X-Request-ID: 550e8400-e29b-41d4-a716-446655440000
```

The request ID can be used to correlate application logs in AWS CloudWatch.

### Logging

RequestContextMiddleware records request status, duration and unexpected exception types.

Exception handlers do not duplicate request logging.

Application and infrastructure logs must not contain authentication tokens, raw request bodies, AI prompts, uploaded documents or sensitive exception content.

### Run Exception Tests

```bash
python -m pytest tests/unit/test_exceptions.py -v

python -m pytest tests/unit/test_exception_handlers.py -v
```

### Run All Unit Tests

```bash
python -m pytest tests/unit/ -v
```

### Design Principles

- Keep business logic outside exception handlers.
- Raise FlowError for expected workflow errors.
- Preserve the API contract error response format.
- Do not convert every AWS error into a client error.
- Use conditional writes to prevent concurrent modification conflicts.
- Never expose internal exception messages.
- Preserve default FastAPI validation behavior.
- Do not catch and silently ignore unexpected exceptions.

### Current Limitations

Actual DynamoDB integration will be implemented in Module 6.

Repository-specific conflict messages and transaction item mapping will be implemented with the corresponding repositories.

API Gateway authentication failures occur before the application is invoked.

Errors occurring after a streaming response has started require stream-specific handling.

Infrastructure-level exception logging must be reviewed during production deployment.