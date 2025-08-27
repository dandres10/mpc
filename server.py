#!/usr/bin/env python3

import asyncio
import json
import logging
from typing import Dict, Any
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import uvicorn


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


app = FastAPI()


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


TOOLS = [
    {
        "name": "calculator",
        "description": "Realizar cálculos matemáticos",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Expresión matemática a evaluar (ej: '2 + 3 * 4')",
                }
            },
            "required": ["expression"],
        },
    }
]


async def execute_calculator(expression: str) -> str:
    """Ejecutar calculadora"""
    try:

        allowed_chars = set("0123456789+-*/(). ")
        if not all(c in allowed_chars for c in expression):
            return f"Error: Expresión '{expression}' contiene caracteres no permitidos"

        result = eval(expression)
        return f"Resultado: {expression} = {result}"
    except Exception as e:
        return f"Error en cálculo: {str(e)}"


async def stream_response(response_data: dict):
    """Generar respuesta en formato Server-Sent Events"""
    yield f"event: message\n"
    yield f"data: {json.dumps(response_data)}\n\n"


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    """Endpoint principal MCP que maneja todas las peticiones"""
    try:
        body = await request.json()
        method = body.get("method", "")
        request_id = body.get("id", 1)
        params = body.get("params", {})

        logger.info(f"MCP Request: {method}")

        if method == "initialize":
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"listChanged": False},
                        "prompts": {"listChanged": False},
                    },
                    "serverInfo": {"name": "calculator-mcp", "version": "1.0.0"},
                },
            }

        elif method == "tools/list":
            response = {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}

        elif method == "prompts/list":
            response = {"jsonrpc": "2.0", "id": request_id, "result": {"prompts": []}}

        elif method == "notifications/initialized":
            response = {"jsonrpc": "2.0", "id": request_id, "result": {}}

        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})

            if tool_name == "calculator":
                expression = arguments.get("expression", "")
                result = await execute_calculator(expression)

                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {"content": [{"type": "text", "text": result}]},
                }
            else:
                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32601,
                        "message": f"Tool '{tool_name}' not found",
                    },
                }

        else:
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": f"Method '{method}' not found"},
            }

        return StreamingResponse(
            stream_response(response),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    except Exception as e:
        logger.error(f"Error processing request: {e}")
        error_response = {
            "jsonrpc": "2.0",
            "id": 1,
            "error": {"code": -32603, "message": f"Internal error: {str(e)}"},
        }
        return StreamingResponse(
            stream_response(error_response), media_type="text/event-stream"
        )


@app.get("/ping")
async def ping():
    """Health check endpoint"""
    return {"status": "ok"}


if __name__ == "__main__":
    logger.info("🚀 Iniciando servidor MCP HTTP (working version) en puerto 8000...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
