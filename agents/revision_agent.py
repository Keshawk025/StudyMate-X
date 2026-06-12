#!/usr/bin/env python3
"""
Compatibility forwarder for revision_agent.
Imports all implementations from agent/revision_agent.py.
"""
from agent.revision_agent import *
from agent.revision_agent import main

if __name__ == "__main__":
    main()
