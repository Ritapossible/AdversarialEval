"""Shared parts every Miner uses.

answer   : the response envelope (fields, evidence, verified, limitations)
params   : tolerant reading of request parameters from JSON or free text
http     : outbound GET with timeouts, retries, size limits and a TTL cache
schema   : the node's published intent schemas, and checks of a result against them
service  : Service and Endpoint, routing one HTTP request to one handler
selftest : run a service against truth cases; the gate before any registration
yamlgen  : the registration YAML, generated from the service's own description
"""
