from fastmcp import FastMCP
import random
import json

mcp= FastMCP("Simple Calculator")

@mcp.tool
def add(a: float, b: float) -> float:
    """Add two numbers."""
    return a + b

@mcp.tool
def random_numbers(mini_val: int=1, max_val: int=100) -> int:
    """Generate random number between 1-100"""
    return random.randint(mini_val,max_val)

@mcp.resource("info://server")
def server_info() -> str:
    info = {
        "name": "Simple Calculator Server",
        "version": "1.0.0",
        "description": "A basic MCP server with math tools",
        "tools": ["add", "random_number"],
        "author": "Your Name"
    }
    return json. dumps (info, indent=2)

if __name__== "main":
    mcp.run (transport="http", host="0.0.0.0", port=8000)