"""Create HR Agent Custom Connector in Power Platform via REST API.

Usage:
    APP_SERVICE_URL=https://<your-app>.azurewebsites.net \
    ENV_ID=<your-power-platform-env-id> \
    python scripts/create_connector.py

Requires:
    - az login done
    - pip install certifi
"""
import os, subprocess, json, ssl, urllib.request, urllib.error, certifi

APP_SERVICE_URL = os.environ["APP_SERVICE_URL"]   # e.g. https://<your-app>.azurewebsites.net
ENV_ID = os.environ["ENV_ID"]                     # Power Platform environment ID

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


# Swagger 2.0 spec (Power Platform requires 2.0, not OpenAPI 3.0)
SWAGGER2 = {
    "swagger": "2.0",
    "info": {
        "title": "HR Agent API",
        "description": "HR Agent. Answers HR policy and leave management questions.",
        "version": "1.0.0"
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
                "description": "Send a question to the HR Agent. Routes to HR Knowledge or Leave Agent automatically.",
                "parameters": [{
                    "in": "body", "name": "body", "required": True,
                    "schema": {"$ref": "#/definitions/ChatRequest"}
                }],
                "responses": {
                    "200": {"description": "Successful response", "schema": {"$ref": "#/definitions/ChatResponse"}},
                    "500": {"description": "Internal server error"}
                }
            }
        },
        "/api/health": {
            "get": {
                "operationId": "HealthCheck",
                "summary": "Health check",
                "description": "Returns the health status of the HR Agent API.",
                "parameters": [],
                "responses": {"200": {"description": "API is healthy", "schema": {"$ref": "#/definitions/HealthResponse"}}}
            }
        }
    },
    "definitions": {
        "ChatRequest": {
            "type": "object", "required": ["message"],
            "properties": {
                "message": {"type": "string", "description": "The employee's HR question", "x-ms-summary": "Message"},
                "conversation_id": {"type": "string", "description": "Optional conversation ID", "x-ms-summary": "Conversation ID"},
                "user_email": {"type": "string", "description": "Employee email address", "x-ms-summary": "User Email"}
            }
        },
        "ChatResponse": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "The HR Agent's answer", "x-ms-summary": "Answer"},
                "agent": {"type": "string", "description": "Which agent answered", "x-ms-summary": "Agent"},
                "sources": {"type": "array", "items": {"type": "string"}, "x-ms-summary": "Sources"},
                "conversation_id": {"type": "string", "x-ms-summary": "Conversation ID"},
                "timestamp": {"type": "string", "format": "date-time", "x-ms-summary": "Timestamp"}
            }
        },
        "HealthResponse": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "x-ms-summary": "Status"},
                "version": {"type": "string", "x-ms-summary": "Version"}
            }
        }
    }
}

body = {
    "properties": {
        "displayName": "HR Agent",
        "description": "HR Agent for Nexus Dynamics - HR policies and leave management via Azure AI.",
        "openApiDefinition": SWAGGER2,
        "backendService": {"serviceUrl": APP_SERVICE_URL},
        "connectionParameters": {},
        "environment": {"name": ENV_ID}
    }
}

print("\nCreating custom connector...")
url = f"https://api.powerapps.com/providers/Microsoft.PowerApps/apis?api-version=2023-06-01&environmentName={ENV_ID}"
s, d = api_req("POST", url, body)
print(f"Status: {s}")
if s in (200, 201):
    cid = d.get("name", "")
    print(f"\n✅ Connector created! ID: {cid}")
    print(f"   URL: https://make.powerapps.com/environments/{ENV_ID}/customconnectors/{cid}")
else:
    print(json.dumps(d, indent=2)[:800])
