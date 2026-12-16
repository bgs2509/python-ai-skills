.PHONY: install-symlinks check-skills test test-collection ci

# Install the current release into the Codex profile.
install-symlinks:
	@python3 scripts/install_skills.py apply

# Validate the native skill inventory and callable procedure graph.
check-skills:
	@python3 scripts/skill_inventory.py

# Full sweep of the repository tests.
# full-audit and project-sync each run from their own directory for pytest.ini.
# File filters in .pre-commit-config.yaml select the commit-time suites.
test:
	@python3 -m pytest claude-home/hooks/test_block_no_verify.py \
	                   claude-home/hooks/test_big_read_nudge.py \
	                   claude-home/hooks/test_branch_name_check.py \
	                   claude-home/hooks/test_explanation_terms.py \
	                   claude-home/hooks/test_delegation_pool_nudge.py \
	                   claude-home/hooks/test_git_finish_router.py \
	                   claude-home/hooks/test_skill_finish_guard.py \
	                   claude-home/hooks/test_principles_inject.py \
	                   claude-home/hooks/test_task_level_inject.py \
	                   claude-home/hooks/test_question_memo_inject.py \
	                   claude-home/hooks/test_glossary.py \
	                   claude-home/hooks/test_principles_compatibility.py \
	                   shared/test_glossary_check.py \
	                   shared/test_git_guard.py \
	                   shared/test_instructions.py \
	                   shared/test_principles_ssot.py \
	                   Skills/python-development/python-init/test_bootstrap.py \
	                   claude-home/housekeeping/test_housekeeping.py \
	                   claude-home/scripts/test_model_run.py \
	                   claude-home/scripts/test_model_stats.py \
	                   claude-home/scripts/test_skill_stats.py \
	                   claude-home/scripts/test_git_finish_state.py \
	                   claude-home/scripts/test_git_worktree_state.py \
	                   scripts/test_install_claude_symlinks.py \
	                   scripts/test_install_skills.py \
	                   scripts/test_codex_startup.py \
	                   scripts/test_commit_gates.py \
	                   scripts/test_skill_inventory.py \
	                   scripts/test_skill_contracts.py \
	                   scripts/test_routing_acceptance.py \
	                   scripts/test_run_operation.py \
	                   scripts/test_vacancy_workflow.py \
	                   scripts/test_pi_isolated_launch.py \
	                   scripts/test_pi_spark_profile.py \
	                   scripts/test_pi_orca_transport.py \
	                   scripts/test_pi_revision_packet.py \
	                   scripts/test_pi_handoff_protocol.py -q
	@python3 -m pytest Skills/audit-and-progress/audit-loop/tests -q
	@python3 -m pytest Skills/audit-and-progress/plan-progress-page/scripts -q
	@python3 -m pytest Skills/audit-and-progress/progress-watch/tests -q
	@cd Skills/audit-and-progress/full-audit && python3 -m pytest
	@cd Skills/git-and-sync/project-sync && python3 -m pytest

# Compare pytest identities across the recipe and independent repository discovery.
test-collection:
	@python3 scripts/test_skill_inventory.py

# Scan commits reachable from HEAD and run the local CI quality checks.
ci:
	@gitleaks detect --no-banner --redact --log-opts=HEAD
	@pre-commit validate-config
	@$(MAKE) check-skills test test-collection
