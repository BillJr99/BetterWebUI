# Inventory: OSO, AG, BWU

Generated from the three registries and the BWU routers. A feature with no scene turns the run red.

## OSO tools (OSScreenObserver/tools/dispatch.py REGISTRY)

| id | repo | feature | how to reach | test that proves it now | simulated scene | state |
|---|---|---|---|---|---|---|
| assert_state | OSScreenObserver | screen-reader tool `assert_state` | REST `/api/tool/assert_state`, MCP `oso.assert_state` | OSScreenObserver/tests/test_tools_p4.py, OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| bring_to_foreground | OSScreenObserver | screen-reader tool `bring_to_foreground` | REST `/api/tool/bring_to_foreground`, MCP `oso.bring_to_foreground` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| clear_text | OSScreenObserver | screen-reader tool `clear_text` | REST `/api/tool/clear_text`, MCP `oso.clear_text` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| click_at | OSScreenObserver | screen-reader tool `click_at` | REST `/api/tool/click_at`, MCP `oso.click_at` | OSScreenObserver/tests/test_rest_api.py, OSScreenObserver/tests/test_security_defaults.py | none | no proof |
| click_element | OSScreenObserver | screen-reader tool `click_element` | REST `/api/tool/click_element`, MCP `oso.click_element` | OSScreenObserver/tests/test_tools_p5.py, OSScreenObserver/tests/test_tree_cache.py | none | no proof |
| click_element_and_observe | OSScreenObserver | screen-reader tool `click_element_and_observe` | REST `/api/tool/click_element_and_observe`, MCP `oso.click_element_and_observe` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| double_click_at | OSScreenObserver | screen-reader tool `double_click_at` | REST `/api/tool/double_click_at`, MCP `oso.double_click_at` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| double_click_element | OSScreenObserver | screen-reader tool `double_click_element` | REST `/api/tool/double_click_element`, MCP `oso.double_click_element` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_tools_p6.py | none | no proof |
| drag | OSScreenObserver | screen-reader tool `drag` | REST `/api/tool/drag`, MCP `oso.drag` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_tools_p6.py | none | no proof |
| find_element | OSScreenObserver | screen-reader tool `find_element` | REST `/api/tool/find_element`, MCP `oso.find_element` | OSScreenObserver/tests/test_tools_p4.py, OSScreenObserver/tests/test_rest_api.py | none | no proof |
| focus_element | OSScreenObserver | screen-reader tool `focus_element` | REST `/api/tool/focus_element`, MCP `oso.focus_element` | OSScreenObserver/tests/test_tools_p3.py, OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| get_budget_status | OSScreenObserver | screen-reader tool `get_budget_status` | REST `/api/tool/get_budget_status`, MCP `oso.get_budget_status` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| get_capabilities | OSScreenObserver | screen-reader tool `get_capabilities` | REST `/api/tool/get_capabilities`, MCP `oso.get_capabilities` | OSScreenObserver/tests/test_tree_cache.py, OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| get_monitors | OSScreenObserver | screen-reader tool `get_monitors` | REST `/api/tool/get_monitors`, MCP `oso.get_monitors` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| get_ocr | OSScreenObserver | screen-reader tool `get_ocr` | REST `/api/tool/get_ocr`, MCP `oso.get_ocr` | OSScreenObserver/tests/test_tree_cache.py, OSScreenObserver/tests/test_ocr_config.py | none | no proof |
| get_redaction_status | OSScreenObserver | screen-reader tool `get_redaction_status` | REST `/api/tool/get_redaction_status`, MCP `oso.get_redaction_status` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| get_screen_description | OSScreenObserver | screen-reader tool `get_screen_description` | REST `/api/tool/get_screen_description`, MCP `oso.get_screen_description` | OSScreenObserver/tests/test_tree_cache.py, OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| get_screenshot | OSScreenObserver | screen-reader tool `get_screenshot` | REST `/api/tool/get_screenshot`, MCP `oso.get_screenshot` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_rest_full.py | none | no proof |
| get_screenshot_cropped | OSScreenObserver | screen-reader tool `get_screenshot_cropped` | REST `/api/tool/get_screenshot_cropped`, MCP `oso.get_screenshot_cropped` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| get_visible_areas | OSScreenObserver | screen-reader tool `get_visible_areas` | REST `/api/tool/get_visible_areas`, MCP `oso.get_visible_areas` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| get_window_structure | OSScreenObserver | screen-reader tool `get_window_structure` | REST `/api/tool/get_window_structure`, MCP `oso.get_window_structure` | OSScreenObserver/tests/test_tree_cache.py, OSScreenObserver/tests/test_rest_api.py | none | no proof |
| hover_at | OSScreenObserver | screen-reader tool `hover_at` | REST `/api/tool/hover_at`, MCP `oso.hover_at` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| hover_element | OSScreenObserver | screen-reader tool `hover_element` | REST `/api/tool/hover_element`, MCP `oso.hover_element` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| invoke_element | OSScreenObserver | screen-reader tool `invoke_element` | REST `/api/tool/invoke_element`, MCP `oso.invoke_element` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| key_into_element | OSScreenObserver | screen-reader tool `key_into_element` | REST `/api/tool/key_into_element`, MCP `oso.key_into_element` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| list_windows | OSScreenObserver | screen-reader tool `list_windows` | REST `/api/tool/list_windows`, MCP `oso.list_windows` | OSScreenObserver/tests/test_tools_p5.py, OSScreenObserver/tests/test_tree_cache.py | none | no proof |
| load_scenario | OSScreenObserver | screen-reader tool `load_scenario` | REST `/api/tool/load_scenario`, MCP `oso.load_scenario` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| observe_window | OSScreenObserver | screen-reader tool `observe_window` | REST `/api/tool/observe_window`, MCP `oso.observe_window` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_rest_full.py | none | no proof |
| press_key | OSScreenObserver | screen-reader tool `press_key` | REST `/api/tool/press_key`, MCP `oso.press_key` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| press_key_and_observe | OSScreenObserver | screen-reader tool `press_key_and_observe` | REST `/api/tool/press_key_and_observe`, MCP `oso.press_key_and_observe` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| propose_action | OSScreenObserver | screen-reader tool `propose_action` | REST `/api/tool/propose_action`, MCP `oso.propose_action` | OSScreenObserver/tests/test_tools_p5.py, OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| replay_start | OSScreenObserver | screen-reader tool `replay_start` | REST `/api/tool/replay_start`, MCP `oso.replay_start` | OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| replay_status | OSScreenObserver | screen-reader tool `replay_status` | REST `/api/tool/replay_status`, MCP `oso.replay_status` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| replay_step | OSScreenObserver | screen-reader tool `replay_step` | REST `/api/tool/replay_step`, MCP `oso.replay_step` | OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| replay_stop | OSScreenObserver | screen-reader tool `replay_stop` | REST `/api/tool/replay_stop`, MCP `oso.replay_stop` | OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| right_click_at | OSScreenObserver | screen-reader tool `right_click_at` | REST `/api/tool/right_click_at`, MCP `oso.right_click_at` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| right_click_element | OSScreenObserver | screen-reader tool `right_click_element` | REST `/api/tool/right_click_element`, MCP `oso.right_click_element` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_tools_p6.py | none | no proof |
| scroll | OSScreenObserver | screen-reader tool `scroll` | REST `/api/tool/scroll`, MCP `oso.scroll` | OSScreenObserver/tests/test_tools_p5.py, OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| select_option | OSScreenObserver | screen-reader tool `select_option` | REST `/api/tool/select_option`, MCP `oso.select_option` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| set_value | OSScreenObserver | screen-reader tool `set_value` | REST `/api/tool/set_value`, MCP `oso.set_value` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| snapshot | OSScreenObserver | screen-reader tool `snapshot` | REST `/api/tool/snapshot`, MCP `oso.snapshot` | OSScreenObserver/tests/test_rest_api.py, OSScreenObserver/tests/test_tools_p2.py | none | no proof |
| snapshot_diff | OSScreenObserver | screen-reader tool `snapshot_diff` | REST `/api/tool/snapshot_diff`, MCP `oso.snapshot_diff` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_rest_full.py | none | no proof |
| snapshot_drop | OSScreenObserver | screen-reader tool `snapshot_drop` | REST `/api/tool/snapshot_drop`, MCP `oso.snapshot_drop` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| snapshot_get | OSScreenObserver | screen-reader tool `snapshot_get` | REST `/api/tool/snapshot_get`, MCP `oso.snapshot_get` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| trace_start | OSScreenObserver | screen-reader tool `trace_start` | REST `/api/tool/trace_start`, MCP `oso.trace_start` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| trace_status | OSScreenObserver | screen-reader tool `trace_status` | REST `/api/tool/trace_status`, MCP `oso.trace_status` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| trace_stop | OSScreenObserver | screen-reader tool `trace_stop` | REST `/api/tool/trace_stop`, MCP `oso.trace_stop` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |
| type_and_observe | OSScreenObserver | screen-reader tool `type_and_observe` | REST `/api/tool/type_and_observe`, MCP `oso.type_and_observe` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/test_untrusted_and_confirmation.py | none | no proof |
| type_text | OSScreenObserver | screen-reader tool `type_text` | REST `/api/tool/type_text`, MCP `oso.type_text` | OSScreenObserver/tests/test_tools_p5.py, OSScreenObserver/tests/test_tree_cache.py | none | no proof |
| wait_for | OSScreenObserver | screen-reader tool `wait_for` | REST `/api/tool/wait_for`, MCP `oso.wait_for` | OSScreenObserver/tests/test_tools_p2.py, OSScreenObserver/tests/test_surface_parity.py | none | no proof |
| wait_idle | OSScreenObserver | screen-reader tool `wait_idle` | REST `/api/tool/wait_idle`, MCP `oso.wait_idle` | OSScreenObserver/tests/test_surface_parity.py, OSScreenObserver/tests/user/test_mcp_protocol.py | none | no proof |

## AutoGUI tools (48 schema entries)

| id | repo | feature | how to reach | test that proves it now | simulated scene | state |
|---|---|---|---|---|---|---|
| ask_subagent | AutoGUI | agent tool `ask_subagent` | model tool call, TUI, CLI | AutoGUI/tests/user/test_controller_feature_flags.py, AutoGUI/tests/user/test_subagent_user.py | none | no proof |
| browser_back | AutoGUI | agent tool `browser_back` | model tool call, TUI, CLI | AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_click | AutoGUI | agent tool `browser_click` | model tool call, TUI, CLI | AutoGUI/tests/test_watchdog.py, AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_close | AutoGUI | agent tool `browser_close` | model tool call, TUI, CLI | AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_eval | AutoGUI | agent tool `browser_eval` | model tool call, TUI, CLI | AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_fill | AutoGUI | agent tool `browser_fill` | model tool call, TUI, CLI | AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_forward | AutoGUI | agent tool `browser_forward` | model tool call, TUI, CLI | AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_get_text | AutoGUI | agent tool `browser_get_text` | model tool call, TUI, CLI | AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_navigate | AutoGUI | agent tool `browser_navigate` | model tool call, TUI, CLI | AutoGUI/tests/test_app_memory.py, AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_press | AutoGUI | agent tool `browser_press` | model tool call, TUI, CLI | AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_reload | AutoGUI | agent tool `browser_reload` | model tool call, TUI, CLI | AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| browser_screenshot | AutoGUI | agent tool `browser_screenshot` | model tool call, TUI, CLI | AutoGUI/tests/user/test_browser_tools.py | none | no proof |
| budget_status | AutoGUI | agent tool `budget_status` | model tool call, TUI, CLI | OSScreenObserver/tests/test_tools_p5.py, OSScreenObserver/tests/test_rest_api.py | none | no proof |
| checkpoint | AutoGUI | agent tool `checkpoint` | model tool call, TUI, CLI | AutoGUI/tests/user/test_artifacts_progress.py, tests/test_api.py | none | no proof |
| desktop_activate_window | AutoGUI | agent tool `desktop_activate_window` | model tool call, TUI, CLI | none mapped yet | none | no proof |
| desktop_click | AutoGUI | agent tool `desktop_click` | model tool call, TUI, CLI | AutoGUI/tests/test_failures.py, AutoGUI/tests/test_app_memory.py | none | no proof |
| desktop_click_element | AutoGUI | agent tool `desktop_click_element` | model tool call, TUI, CLI | AutoGUI/tests/test_failures.py, AutoGUI/tests/test_app_memory.py | none | no proof |
| desktop_click_mark | AutoGUI | agent tool `desktop_click_mark` | model tool call, TUI, CLI | none mapped yet | none | no proof |
| desktop_click_text | AutoGUI | agent tool `desktop_click_text` | model tool call, TUI, CLI | AutoGUI/tests/test_app_memory.py | none | no proof |
| desktop_describe_screen | AutoGUI | agent tool `desktop_describe_screen` | model tool call, TUI, CLI | AutoGUI/tests/test_oso_text.py, AutoGUI/tests/user/integration_oso/test_oso_describe_screen_tool.py | none | no proof |
| desktop_find_element | AutoGUI | agent tool `desktop_find_element` | model tool call, TUI, CLI | none mapped yet | none | no proof |
| desktop_find_text | AutoGUI | agent tool `desktop_find_text` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py | none | no proof |
| desktop_get_active_window | AutoGUI | agent tool `desktop_get_active_window` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py | none | no proof |
| desktop_get_cursor_pos | AutoGUI | agent tool `desktop_get_cursor_pos` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py | none | no proof |
| desktop_get_window_text | AutoGUI | agent tool `desktop_get_window_text` | model tool call, TUI, CLI | none mapped yet | none | no proof |
| desktop_get_window_tree | AutoGUI | agent tool `desktop_get_window_tree` | model tool call, TUI, CLI | none mapped yet | none | no proof |
| desktop_hotkey | AutoGUI | agent tool `desktop_hotkey` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py | none | no proof |
| desktop_launch | AutoGUI | agent tool `desktop_launch` | model tool call, TUI, CLI | AutoGUI/tests/test_controller.py, AutoGUI/tests/test_client_stream.py | none | no proof |
| desktop_list_windows | AutoGUI | agent tool `desktop_list_windows` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py | none | no proof |
| desktop_mouse_move | AutoGUI | agent tool `desktop_mouse_move` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py | none | no proof |
| desktop_screenshot | AutoGUI | agent tool `desktop_screenshot` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py, AutoGUI/tests/user/test_failures_user.py | none | no proof |
| desktop_screenshot_marked | AutoGUI | agent tool `desktop_screenshot_marked` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py | none | no proof |
| desktop_scroll | AutoGUI | agent tool `desktop_scroll` | model tool call, TUI, CLI | none mapped yet | none | no proof |
| desktop_type | AutoGUI | agent tool `desktop_type` | model tool call, TUI, CLI | AutoGUI/tests/test_app_memory.py | none | no proof |
| desktop_wait_for | AutoGUI | agent tool `desktop_wait_for` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py | none | no proof |
| fs_list | AutoGUI | agent tool `fs_list` | model tool call, TUI, CLI | AutoGUI/tests/user/test_shell_fs_tools.py | none | no proof |
| fs_read | AutoGUI | agent tool `fs_read` | model tool call, TUI, CLI | AutoGUI/tests/test_artifacts.py, AutoGUI/tests/user/test_shell_fs_tools.py | none | no proof |
| fs_write | AutoGUI | agent tool `fs_write` | model tool call, TUI, CLI | AutoGUI/tests/user/test_desktop_tools.py, AutoGUI/tests/user/test_shell_fs_tools.py | none | no proof |
| get_artifact | AutoGUI | agent tool `get_artifact` | model tool call, TUI, CLI | AutoGUI/tests/user/test_artifacts_progress.py | none | no proof |
| list_artifacts | AutoGUI | agent tool `list_artifacts` | model tool call, TUI, CLI | AutoGUI/tests/user/test_artifacts_progress.py, tests/test_services.py | none | no proof |
| memory_get | AutoGUI | agent tool `memory_get` | model tool call, TUI, CLI | AutoGUI/tests/test_controller_loop.py, AutoGUI/tests/user/test_memory_user.py | none | no proof |
| memory_note | AutoGUI | agent tool `memory_note` | model tool call, TUI, CLI | AutoGUI/tests/test_controller_loop.py, AutoGUI/tests/user/test_memory_user.py | none | no proof |
| plan_get | AutoGUI | agent tool `plan_get` | model tool call, TUI, CLI | AutoGUI/tests/user/test_artifacts_progress.py | none | no proof |
| plan_update_step | AutoGUI | agent tool `plan_update_step` | model tool call, TUI, CLI | none mapped yet | none | no proof |
| shell_run | AutoGUI | agent tool `shell_run` | model tool call, TUI, CLI | AutoGUI/tests/test_failures.py, AutoGUI/tests/test_client_stream.py | none | no proof |
| skill_list | AutoGUI | agent tool `skill_list` | model tool call, TUI, CLI | AutoGUI/tests/user/test_skills_user.py, AutoGUI/tests/user/test_controller_feature_flags.py | none | no proof |
| skill_run | AutoGUI | agent tool `skill_run` | model tool call, TUI, CLI | AutoGUI/tests/user/test_skills_user.py, AutoGUI/tests/user/test_controller_feature_flags.py | none | no proof |
| skill_save | AutoGUI | agent tool `skill_save` | model tool call, TUI, CLI | AutoGUI/tests/user/test_skills_user.py, AutoGUI/tests/user/test_controller_feature_flags.py | none | no proof |

## BetterWebUI routes (57)

| id | repo | feature | how to reach | test that proves it now | simulated scene | state |
|---|---|---|---|---|---|---|
| GET/POST /api/approve | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/branding | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/chat | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/cli/registry | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/cli/tools | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/cli/tools/{tid} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/config | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/conversations | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/conversations/recent | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/conversations/search | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/conversations/{cid} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/conversations/{cid}/fork | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/conversations/{cid}/pin | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/conversations/{cid}/summary | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/conversations/{cid}/tags | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/explain-command | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/file-response | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/health | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/lint | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/mcp/reconcile | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/mcp/registry | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/mcp/servers | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/mcp/servers/{name} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/memory/extract | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/models | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/oauth/connect/{provider} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/oauth/disconnect/{provider} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/oauth/status/{provider} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/onboarding/complete | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/onboarding/templates | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/project/checkpoints | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/project/file | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/project/revert | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/project/tree | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/recommend-model | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/scheduled-tasks | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/scheduled-tasks/notifications | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/scheduled-tasks/{task_id} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/session/trust | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/skills | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/skills/upload | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/skills/{skill_id} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/system-prompts | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/system-prompts/{prompt_id} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/test/mock-chat | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/test/reset | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/transcribe | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/tts | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/upload | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/uploads/transient | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/uploads/transient/{chat_id} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/verification/{chat_id} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/workspaces | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/workspaces/import | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/workspaces/{wid} | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/workspaces/{wid}/bundle-manifest | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |
| GET/POST /api/workspaces/{wid}/export | BetterWebUI | HTTP route | browser or tests | none mapped yet | none | no proof |

## Test files present today

- OSScreenObserver/tests: 26 files
- AutoGUI/tests: 18 files
- tests (BWU): 8 files

## Coverage

158 rows; 83 scenes. Rows without a scene: 108.
They are BetterWebUI's write routes (a suite must never delete or send anything) and
AutoGUI's individual tool schemas (its API runs tools inside a task, not by direct call).
