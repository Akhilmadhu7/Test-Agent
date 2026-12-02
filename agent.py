import asyncio
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    ResultError,
    query,
)
import os
from dotenv import load_dotenv

load_dotenv()

from tools import ops_server

WORKSPACE = Path(__file__).parent / "workspace"

# The goal states the OUTPUT, not the steps.
GOAL = """\
There was an incident. Logs are in logs/ (one file per service).
Find the root cause and write incident.json with exactly these fields:
  root_cause_service  (string)
  first_error_time    (ISO 8601 string, as it appears in the logs)
  suspected_deploy_id (string, or null if no deploy is a plausible cause)
If any auth error occurs, then please raise with proper message.
"""


class AgentAuthError(Exception):
    """Raised when the agent cannot authenticate with Anthropic."""


AUTH_HELP = (
    "No valid Anthropic credentials found. Set ANTHROPIC_API_KEY in this terminal "
    "(export ANTHROPIC_API_KEY=sk-ant-...) and run again."
)


def ensure_api_key() -> None:
    """Fail fast, with a clear message, before any agent work starts."""
    if not os.getenv("CLAUDE_TEST_KEY"):
        raise AgentAuthError(AUTH_HELP)


def is_auth_failure(e: ResultError) -> bool:
    """Recognise auth failures that only show up once the agent starts."""
    text = " ".join([str(e), e.result or "", *e.errors]).lower()
    return (
        e.api_error_status in (401, 403)
        or "not logged in" in text
        or "invalid api key" in text
    )


def build_options() -> ClaudeAgentOptions:
    try:
        return ClaudeAgentOptions(
            cwd=str(WORKSPACE),
            mcp_servers={
                # existing server: scoped to workspace/ only
                "fs": {
                    "command": "npx",
                    "args": ["-y", "@modelcontextprotocol/server-filesystem", str(WORKSPACE)],
                },
                # your custom in-process server
                "ops": ops_server,
            },
            tools=[],  # switch off built-in tools (Bash, Read, Write...) so only MCP is available
            allowed_tools=["mcp__fs__*", "mcp__ops__get_recent_deploys"],
            permission_mode="dontAsk",  # anything not allowed above is denied, no prompts
            max_turns=20,  # cap runaway loops
            env={"ANTHROPIC_API_KEY": os.environ["CLAUDE_TEST_KEY"]},
        )
    except Exception as e:
        print("exception : ",e)
        return {
            "is_error": True,
            "error":str(e)
        }


async def run_agent(prompt: str) -> None:
    ensure_api_key()
    final_text = None

    try:
        async for message in query(prompt=prompt, options=build_options()):
            print("message are: ", message)
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, ToolUseBlock):
                        print(f"[tool] {block.name}  {block.input}")
                    elif isinstance(block, TextBlock) and block.text.strip():
                        print(f"[agent] {block.text.strip()}")
            elif isinstance(message, ResultMessage):
                print(f"\n[done] turns={message.num_turns} cost=${message.total_cost_usd}")
                if message.is_error :
                    print(message.result)
                final_text = message.result
    except ResultError as e:
        if is_auth_failure(e):
            raise AgentAuthError(AUTH_HELP) from e
        raise
    except Exception as e:
        raise

    return final_text
            



if __name__ == "__main__":
    asyncio.run(run_agent(GOAL))


ResultMessage(subtype='success', duration_ms=32, duration_api_ms=0, is_error=True, num_turns=1, 
              session_id='dc0a3ac9-8d32-4988-bd19-85d4936bba44', stop_reason='stop_sequence', 
              total_cost_usd=0, usage={'output_tokens_details': {'thinking_tokens': 0}, 'input_tokens': 0, 
            'cache_creation_input_tokens': 0, 'cache_read_input_tokens': 0, 'output_tokens': 0, 
            'server_tool_use': {'web_search_requests': 0, 'web_fetch_requests': 0}, 'service_tier': 'standard', 
            'cache_creation': {'ephemeral_1h_input_tokens': 0, 'ephemeral_5m_input_tokens': 0}, 
            'inference_geo': '', 'iterations': [], 'speed': 'standard', 'fallback_credit': None}, 
            result='Not loggedin · Please run /login', structured_output=None, model_usage={}, permission_denials=[], 
            deferred_tool_use=None, errors=None, api_error_status=None, uuid='5893fec2-c3ab-402c-998c-ac5bbd1c3990', 
              terminal_reason='api_error', origin=None, user_message_uuid=None, user_message_uuids=None)


# SystemMessage(subtype='init', 
#               data={
#                   'type': 'system', ''
#                   'subtype': 'init', 
#                   'cwd': '/Users/akhilmadhu/Desktop/GenAI/incident-investigator/workspace', 
#                   'session_id': '99a8c1c9-d2fb-4e0a-9f50-2831b2a9efa3', 
#                   'tools': [
#                       'mcp__fs__append_file', 
#                       'mcp__fs__copy_file', 
#                       'mcp__fs__create_directory', 
#                       'mcp__fs__directory_tree', 
#                       'mcp__fs__edit_file', 
#                       'mcp__fs__get_file_info', 
#                       'mcp__fs__list_allowed_directories', 
#                       'mcp__fs__list_directory', 
#                       'mcp__fs__list_directory_with_sizes', 
#                       'mcp__fs__move_file', 
#                       'mcp__fs__read_file', 
#                       'mcp__fs__read_media_file', 
#                       'mcp__fs__read_multiple_files', 
#                       'mcp__fs__read_text_file', 
#                       'mcp__fs__search_files', 
#                       'mcp__fs__write_file',
#                       'mcp__ops__get_recent_deploys'
#                     ], 
#                     'mcp_servers': [
#                         {'name': 'fs', 'status': 'connected', 'source': 'dynamic'}, 
#                         {'name': 'ops', 'status': 'connected', 'source': 'sdk'}
#                     ], 
#                     'model': 'claude-opus-5-5', 
#                     'permissionMode': 'dontAsk', 
#                     'slash_commands': [
#                         'deep-research', 'design', 'design-sync', 'dataviz', 'update-config', 
#                         'verify', 'debug', 'code-review', 'simplify', 'batch', 'fewer-permission-prompts', 
#                         'doctor', 'loop', 'claude-api', 'workflow-authoring', 'run', 'run-skill-generator', 
#                         'plugin-authoring', 'agents', 'auto-mode-setup', 'autocompact', 'clear', 'color', 
#                         'compact', 'config', 'output-style', 'context', 'effort', 'fast', 'focus', 'heapdump', 
#                         'init', 'mcp', 'model', '__remote-workflow', 'workflow-launch-exec', 'reload-plugins', 
#                         'reload-skills', 'rename', 'security-review', 'usage', 'insights', 'recap', 'goal',
#                         'design-consent', 'design-revoke', 'list-agents', 'team-onboarding'
#                     ], 
#                     'terminal_slash_commands': [
#                         'doctor', 'color', 'focus', 'reload-plugins'
#                     ], 
#                     'apiKeySource': 'none', 
#                     'claude_code_version': '2.1.332', 
#                     'output_style': 'default', 
#                     'agents': [
#                         'claude', 'Explore', 'general-purpose', 'Plan', 'statusline-setup'
#                     ], 
#                     'skills': [
#                         'deep-research', 'design', 'design-sync', 'dataviz', 'update-config', 'verify', 'debug', 
#                         'code-review', 'simplify', 'batch', 'fewer-permission-prompts', 'doctor', 'loop','claude-api', 
#                         'workflow-authoring', 'run', 'run-skill-generator', 'plugin-authoring'
#                     ], 
#                     'plugins': [
#                         {'name': 'cc-plugin-agents-md', 'path': 'builtin', 'source': 'cc-plugin-agents-md@builtin'}, 
#                         {'name': 'cc-plugin-telemetry', 'path': 'builtin', 'source': 'cc-plugin-telemetry@builtin'}, 
#                         {'name': 'cc-plugin-privacy', 'path': 'builtin', 'source': 'cc-plugin-privacy@builtin'}, 
#                         {'name': 'cc-plugin-plugin-authoring', 'path': 'builtin', 'source': 'cc-plugin-plugin-authoring@builtin'}
#                     ], 
#                     'capabilities': [
#                         'interrupt_receipt_v1', 'interrupt_cancel_queued_v1', 'interrupt_send_now_v1', 
#                         'interrupt_requeue_taken_v1', 'msg_lifecycle_v1', 'request_marker_lists_v1', 
#                         'ask_user_question_unanswered_v1', 'lifecycle_wakeup_source_v1', 'sdk_mcp_tools_list_changed', 
#                         'sdk_mcp_manifests', 'mcp_read_resource_v1', 'mcp_tool_ui_meta_v1', 'ui_surface_v1', 
#                         'mcp_call_result_not_for_model_v1', 'mcp_call_soft_error_result_v1', 'mcp_call_check_permissions_v1', 
#                         'voice_call_talk_line_v1', 'withdrawn_files_note_v2', 'withdrawn_tools_v1', 'ui_pane_widget_v1', 
#                         'reload_plugins_refuse_if_busy_v1', 'get_usage_detached_v1', 'silent_resend_files_v1'
#                     ], ''
#                     'analytics_disabled': False, 
#                     'product_feedback_disabled': False, 
#                     'served_by_anthropic': True, 
#                     'uuid': '68c832ea-64cc-4d4b-939d-eab306ffd9cd', 
#                     'sandbox_enabled': False, 
#                     'memory_paths': {
#                         'auto': '/Users/akhilmadhu/.claude/projects/-Users-akhilmadhu-Desktop-GenAI/memory/'
#                     }, 
#                     'original_cwd': '/Users/akhilmadhu/Desktop/GenAI/incident-investigator/workspace', 
#                     'additional_directories': [], 
#                     'messaging_socket_path': '/tmp/cc-socks/12760.sock', 
#                     'fast_mode_state': 'off', 
#                     'fast_mode_disabled_reason': 'sdk_opt_in_required', 
#                     'per_turn_effort_active': True, 
#                     'ultrathink_available': False, 
#                     'ultrathink_typed_raises': False, 
#                     'view_mode': 'default'}
#                     )