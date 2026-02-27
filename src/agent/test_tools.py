"""Quick test script for tools."""
import sys
sys.path.insert(0, '.')
from dotenv import load_dotenv
load_dotenv('../../.env')
from config import Config
from tools import run_kql_query, correlate_operation

config = Config()

# Find a non-zero operation ID
result = run_kql_query(
    'AppExceptions | where OperationId != "00000000000000000000000000000000" | project OperationId | take 1',
    config, timespan_hours=24
)
print("Operation ID search:", result)

import json
data = json.loads(result)
if data.get("data"):
    op_id = data["data"][0]["OperationId"]
    print(f"\nCorrelating operation: {op_id}")
    corr = correlate_operation(op_id, config)
    print(corr[:2000])
else:
    print("No non-zero operation IDs found, testing with a dummy...")
    corr = correlate_operation("test123", config)
    print(corr[:1000])
