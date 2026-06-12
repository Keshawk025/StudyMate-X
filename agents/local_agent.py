#!/usr/bin/env python3
"""
Compatibility forwarder for local_agent.
Imports all implementations from agent/local_agent.py.
"""
from agent.local_agent import *
from agent.local_agent import main

if __name__ == "__main__":
    main()
