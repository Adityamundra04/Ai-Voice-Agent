import ast
import sys

try:
    with open('backend/business/agent.py', 'r', encoding='utf-8') as f:
        source = f.read()
    ast.parse(source)
    print("Syntax OK - agent.py parses correctly")
except SyntaxError as e:
    print(f"Syntax error at line {e.lineno}: {e.msg}")
    sys.exit(1)
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
