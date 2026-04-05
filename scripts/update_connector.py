"""Update HR Agent Custom Connector with Leave API endpoints.

Usage:
    APP_SERVICE_URL=https://<your-app>.azurewebsites.net \
    ENV_ID=<your-power-platform-env-id> \
    CONNECTOR_ID=<your-connector-id> \
    python scripts/update_connector.py

Requires:
    - az login done
    - pip install certifi
"""
import os, subprocess, json, ssl, urllib.request, urllib.error, certifi

APP_SERVICE_URL = os.environ["APP_SERVICE_URL"]   # e.g. https://<your-app>.azurewebsites.net
ENV_ID = os.environ["ENV_ID"]                     # Power Platform environment ID
CONNECTOR_ID = os.environ["CONNECTOR_ID"]         # Custom connector ID from create_connector.py

token = subprocess.run(
    ["az", "account", "get-access-token", "--resource", "https://service.powerapps.com/",
     "--query", "accessToken", "-o", "tsv"],
    capture_output=True, text=True
).stdout.strip()
print(f"Token acquired: {len(token)} chars")

ctx = ssl.create_default_context(cafile=certifi.where())


def api_req(method, url, body=None):
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, method=method,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=30) as r:
            c = r.read()
            return r.status, (json.loads(c) if c else {})
    except urllib.error.HTTPError as e:
        c = e.read()
        try:
            return e.code, json.loads(c)
        except:
            return e.code, {"raw": c.decode("utf-8", "replace")[:600]}


# Full Swagger 2.0 spec with leave endpoints
SWAGGER2 = {
    "swagger": "2.0",
    "info": {
        "title": "HR Agent API",
        "description": "HR Agent. HR policies, leave balance, leave requests, and leave history.",
        "version": "2.0.0"
    },
    "host": APP_SERVICE_URL.replace("https://", ""),
    "basePath": "/",
    "schemes": ["https"],
    "consumes": ["application/json"],
    "produces": ["application/json"],
    "paths": {
        "/api/chat": {
            "post": {
                "operationId": "ChatWithHRAgent",
                "summary": "Chat with HR Agent",
                "description": "Ask any HR question. Routes to HR Knowledge (policies, handbook) or Leave Agent automatically.",
                "parameters": [{"in": "body", "name": "body", "required": True, "schema": {"$ref": "#/definitions/ChatRequest"}}],
                "responses": {
                    "200": {"description": "Success", "schema": {"$ref": "#/definitions/ChatResponse"}},
                    "500": {"description": "Error"}
                }
            }
        },
        "/api/leave/balance": {
            "post": {
                "operationId": "GetLeaveBalance",
                "summary": "Get leave balance",
                "description": "Get an employee's remaining leave days (annual, personal, sick).",
                "parameters": [{"in": "body", "name": "body", "required": True, "schema": {"$ref": "#/definitions/LeaveBalanceRequest"}}],
                "responses": {
                    "200": {"description": "Success", "schema": {"$ref": "#/definitions/LeaveBalanceResponse"}},
                    "500": {"description": "Error"}
                }
            }
        },
        "/api/leave/request": {
            "post": {
                "operationId": "CreateLeaveRequest",
                "summary": "Create leave request",
                "description": "Submit a new leave request for an employee.",
                "parameters": [{"in": "body", "name": "body", "required": True, "schema": {"$ref": "#/definitions/CreateLeaveRequest"}}],
                "responses": {
                    "200": {"description": "Success", "schema": {"$ref": "#/definitions/CreateLeaveResponse"}},
                    "500": {"description": "Error"}
                }
            }
        },
        "/api/leave/history": {
            "post": {
                "operationId": "GetLeaveHistory",
                "summary": "Get leave history",
                "description": "Get the leave request history for an employee.",
                "parameters": [{"in": "body", "name": "body", "required": True, "schema": {"$ref": "#/definitions/LeaveHistoryRequest"}}],
                "responses": {
                    "200": {"description": "Success", "schema": {"$ref": "#/definitions/LeaveHistoryResponse"}},
                    "500": {"description": "Error"}
                }
            }
        },
        "/api/health": {
            "get": {
                "operationId": "HealthCheck",
                "summary": "Health check",
                "description": "Returns API health status.",
                "parameters": [],
                "responses": {"200": {"description": "Healthy"}}
            }
        }
    },
    "definitions": {
        "ChatRequest": {
            "type": "object", "required": ["message"],
            "properties": {
                "message": {"type": "string", "x-ms-summary": "Message", "description": "HR question"},
                "conversation_id": {"type": "string", "x-ms-summary": "Conversation ID"},
                "user_email": {"type": "string", "x-ms-summary": "User Email"}
            }
        },
        "ChatResponse": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "x-ms-summary": "Answer"},
                "agent": {"type": "string", "x-ms-summary": "Agent"},
                "sources": {"type": "array", "items": {"type": "string"}, "x-ms-summary": "Sources"},
                "conversation_id": {"type": "string", "x-ms-summary": "Conversation ID"},
                "timestamp": {"type": "string", "x-ms-summary": "Timestamp"}
            }
        },
        "LeaveBalanceRequest": {
            "type": "object", "required": ["user_email"],
            "properties": {
                "user_email": {"type": "string", "x-ms-summary": "User Email", "description": "Employee email address"}
            }
        },
        "LeaveBalanceResponse": {
            "type": "object",
            "properties": {
                "user_email": {"type": "string", "x-ms-summary": "User Email"},
                "annual_used": {"type": "integer", "x-ms-summary": "Annual Used"},
                "personal_used": {"type": "integer", "x-ms-summary": "Personal Used"},
                "sick_used": {"type": "integer", "x-ms-summary": "Sick Used"},
                "annual_remaining": {"type": "integer", "x-ms-summary": "Annual Remaining"},
                "personal_remaining": {"type": "integer", "x-ms-summary": "Personal Remaining"},
                "sick_remaining": {"type": "integer", "x-ms-summary": "Sick Remaining"},
                "message": {"type": "string", "x-ms-summary": "Message"}
            }
        },
        "CreateLeaveRequest": {
            "type": "object", "required": ["user_email", "leave_type", "start_date", "end_date"],
            "properties": {
                "user_email": {"type": "string", "x-ms-summary": "User Email"},
                "leave_type": {"type": "string", "enum": ["annual", "personal", "sick"], "x-ms-summary": "Leave Type"},
                "start_date": {"type": "string", "x-ms-summary": "Start Date", "description": "YYYY-MM-DD"},
                "end_date": {"type": "string", "x-ms-summary": "End Date", "description": "YYYY-MM-DD"},
                "reason": {"type": "string", "x-ms-summary": "Reason"}
            }
        },
        "CreateLeaveResponse": {
            "type": "object",
            "properties": {
                "success": {"type": "boolean", "x-ms-summary": "Success"},
                "message": {"type": "string", "x-ms-summary": "Message"},
                "leave_id": {"type": "string", "x-ms-summary": "Leave ID"}
            }
        },
        "LeaveHistoryRequest": {
            "type": "object", "required": ["user_email"],
            "properties": {
                "user_email": {"type": "string", "x-ms-summary": "User Email"}
            }
        },
        "LeaveHistoryResponse": {
            "type": "object",
            "properties": {
                "user_email": {"type": "string", "x-ms-summary": "User Email"},
                "records": {"type": "array", "items": {"type": "object"}, "x-ms-summary": "Records"},
                "message": {"type": "string", "x-ms-summary": "Message"}
            }
        }
    }
}

body = {
    "properties": {
        "description": "HR Agent for Nexus Dynamics - HR policies, leave balance, leave requests, and leave history.",
        "openApiDefinition": SWAGGER2,
        "backendService": {"serviceUrl": APP_SERVICE_URL},
        "connectionParameters": {},
        "environment": {"name": ENV_ID}
    }
}

print(f"\nUpdating connector {CONNECTOR_ID}...")
url = f"https://api.powerapps.com/providers/Microsoft.PowerApps/apis/{CONNECTOR_ID}?api-version=2023-06-01&$filter=environment+eq+'{ENV_ID}'"
s, d = api_req("PATCH", url, body)
print(f"Status: {s}")
if s in (200, 201):
    print(f"\n✅ Connector updated!")
    print(f"   New operations: ChatWithHRAgent, GetLeaveBalance, CreateLeaveRequest, GetLeaveHistory")
    print(f"   URL: https://make.powerapps.com/environments/{ENV_ID}/customconnectors/{CONNECTOR_ID}")
else:
    print(json.dumps(d, indent=2)[:800])
