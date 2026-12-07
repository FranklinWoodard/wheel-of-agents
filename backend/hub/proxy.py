"""Turn (tool, action name) into an outbound request. Pure: no network, easy to test."""
import os
from collections.abc import Mapping

from .config import Tool


class UnknownAction(Exception):
    pass


class MissingSecret(Exception):
    def __init__(self, env: str):
        super().__init__(env)
        self.env = env


def build_request(tool: Tool, action_name: str, env: Mapping[str, str] = os.environ) -> tuple[str, str, dict]:
    action = tool.actions.get(action_name)
    if action is None:
        raise UnknownAction(action_name)
    headers = {}
    if tool.auth:
        key = env.get(tool.auth.env)
        if not key:
            raise MissingSecret(tool.auth.env)
        headers[tool.auth.header] = key
    return action.method, tool.base_url + action.path, headers
