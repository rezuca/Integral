CC      ?= cc
CFLAGS  ?= -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O2
PYTHON  ?= python3

.PHONY: all test sanitize bench manifest clean

all: integral_bridge integral_mcu_firmware integral_fusion_test integral_can_test integral_mcu_node integral_profile_test integral_quad_test integral_stepper_test integral_watchdog_test integral_pid_test integral_actuator_test integral_diffdrive_test integral_rover_node

integral_bridge: integral_bridge.c
	$(CC) $(CFLAGS) integral_bridge.c -o integral_bridge

integral_mcu_firmware: integral_mcu_firmware.c integral_robotics.h
	$(CC) $(CFLAGS) integral_mcu_firmware.c -o integral_mcu_firmware

integral_fusion_test: integral_fusion_test.c integral_fusion.h
	$(CC) $(CFLAGS) integral_fusion_test.c -o integral_fusion_test

integral_can_test: integral_can_test.c integral_can.h
	$(CC) $(CFLAGS) integral_can_test.c -o integral_can_test

integral_mcu_node: integral_mcu_node.c integral_can.h integral_fusion.h integral_robotics.h
	$(CC) $(CFLAGS) integral_mcu_node.c -o integral_mcu_node

integral_profile_test: integral_profile_test.c integral_motion_profile.h
	$(CC) $(CFLAGS) integral_profile_test.c -o integral_profile_test

integral_quad_test: integral_quad_test.c integral_quadrature.h
	$(CC) $(CFLAGS) integral_quad_test.c -o integral_quad_test

integral_stepper_test: integral_stepper_test.c integral_stepper.h
	$(CC) $(CFLAGS) integral_stepper_test.c -o integral_stepper_test

integral_watchdog_test: integral_watchdog_test.c integral_watchdog.h
	$(CC) $(CFLAGS) integral_watchdog_test.c -o integral_watchdog_test

integral_bench: integral_bench.c
	$(CC) $(CFLAGS) integral_bench.c -o integral_bench

sanitize:
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_bridge.c -o integral_bridge_san
	./integral_bridge_san --selftest
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_mcu_firmware.c -o integral_mcu_san
	./integral_mcu_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_fusion_test.c -o integral_fusion_san
	./integral_fusion_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_can_test.c -o integral_can_san
	./integral_can_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_mcu_node.c -o integral_mcu_node_san
	./integral_mcu_node_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_profile_test.c -o integral_profile_san
	./integral_profile_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_quad_test.c -o integral_quad_san
	./integral_quad_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_stepper_test.c -o integral_stepper_san
	./integral_stepper_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_watchdog_test.c -o integral_watchdog_san
	./integral_watchdog_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_pid_test.c -o integral_pid_san
	./integral_pid_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_actuator_test.c -o integral_actuator_san
	./integral_actuator_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_diffdrive_test.c -o integral_diffdrive_san
	./integral_diffdrive_san
	$(CC) -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O1 -g -fsanitize=address,undefined integral_rover_node.c -o integral_rover_san
	./integral_rover_san
	rm -f integral_bridge_san integral_mcu_san integral_fusion_san integral_can_san integral_mcu_node_san integral_profile_san integral_quad_san integral_stepper_san integral_watchdog_san integral_pid_san integral_actuator_san integral_diffdrive_san integral_rover_san

bench: integral_bench
	./integral_bench
	rm -f integral_bench

manifest:
	$(PYTHON) integral_verify.py --write

test: integral_bridge integral_mcu_firmware integral_fusion_test integral_can_test integral_mcu_node integral_profile_test integral_quad_test integral_stepper_test integral_watchdog_test integral_pid_test integral_actuator_test integral_diffdrive_test integral_rover_node
	@echo "C11 bridge selftest:"
	@./integral_bridge --selftest
	@echo "C11 MCU firmware selftest:"
	@./integral_mcu_firmware
	@echo "Python adapter selftest:"
	@$(PYTHON) integral_adapter.py --selftest
	@echo "Python intake selftest:"
	@$(PYTHON) integral_intake.py --selftest
	@echo "Python organs selftest:"
	@$(PYTHON) integral_organs.py --selftest
	@echo "Python policy selftest:"
	@$(PYTHON) integral_policy.py --selftest
	@echo "Python loop selftest:"
	@$(PYTHON) integral_loop.py --selftest
	@echo "Python confirm selftest:"
	@$(PYTHON) integral_confirm.py --selftest
	@echo "Python senses selftest:"
	@$(PYTHON) integral_senses.py --selftest
	@echo "Unified CLI selftest:"
	@$(PYTHON) integral.py --selftest
	@echo "Local server selftest:"
	@$(PYTHON) integral_server.py --selftest
	@echo "Hardening & replay selftest:"
	@$(PYTHON) integral_hardening.py
	@echo "HMAC webhook selftest:"
	@$(PYTHON) integral_webhook.py --selftest
	@echo "MCP stdio server selftest:"
	@$(PYTHON) integral_mcp.py --selftest
	@echo "Integer metrics selftest:"
	@$(PYTHON) integral_metrics.py --selftest
	@echo "Declarative rules selftest:"
	@$(PYTHON) integral_rules.py --selftest
	@echo "Trace compaction selftest:"
	@$(PYTHON) integral_compact.py --selftest
	@echo "Backup & restore selftest:"
	@$(PYTHON) integral_backup.py --selftest
	@echo "Runtime orchestration selftest:"
	@$(PYTHON) integral_runtime.py --selftest
	@echo "Security & taint selftest:"
	@$(PYTHON) integral_security.py --selftest
	@echo "Zero-trust shield selftest:"
	@$(PYTHON) integral_shield.py --selftest
	@echo "Memory layer selftest:"
	@$(PYTHON) integral_memory.py --selftest
	@echo "Precision micro-memory selftest:"
	@$(PYTHON) integral_micro_memory.py --selftest
	@echo "Bounded self-improvement selftest:"
	@$(PYTHON) integral_self_improve.py --selftest
	@echo "Intel & doctor selftest:"
	@$(PYTHON) integral_intel.py --selftest
	@echo "Ecosystem extras selftest:"
	@$(PYTHON) integral_extras.py --selftest
	@echo "Integral calculus selftest:"
	@$(PYTHON) integral_calculus.py --selftest
	@echo "Identity selftest:"
	@$(PYTHON) integral_identity.py --selftest
	@echo "Robotics supervisor selftest:"
	@$(PYTHON) integral_robotics.py --selftest
	@echo "Motion & A* planner selftest:"
	@$(PYTHON) integral_motion.py --selftest
	@echo "Enterprise control-plane selftest:"
	@$(PYTHON) integral_enterprise.py --selftest
	@echo "Mneme robot-mind bridge selftest:"
	@$(PYTHON) integral_mneme_bridge.py --selftest
	@echo "Swarm coordinator selftest:"
	@$(PYTHON) integral_swarm.py --selftest
	@echo "Sensor fusion & safety envelope selftest:"
	@$(PYTHON) integral_sensor_fusion.py --selftest
	@echo "C11 sensor fusion header selftest:"
	@./integral_fusion_test
	@echo "Autonomous Behavior Tree selftest:"
	@$(PYTHON) integral_mission.py --selftest
	@echo "Odometry & black-box recorder selftest:"
	@$(PYTHON) integral_fleet.py --selftest
	@echo "Closed-loop robotics sim selftest:"
	@$(PYTHON) integral_sim.py --selftest
	@echo "CAN-style binary bus codec selftest:"
	@$(PYTHON) integral_can.py --selftest
	@echo "C11 CAN bus header selftest:"
	@./integral_can_test
	@echo "C11 unified MCU robot node selftest:"
	@./integral_mcu_node
	@echo "C11 motor ramp & diff-drive mixer selftest:"
	@./integral_profile_test
	@echo "C11 quadrature encoder decoder selftest:"
	@./integral_quad_test
	@echo "C11 stepper scheduler & limit guard selftest:"
	@./integral_stepper_test
	@echo "C11 robotics safety watchdog selftest:"
	@./integral_watchdog_test
	@echo "C11 fixed-point PID controller selftest:"
	@./integral_pid_test integral_actuator_test integral_diffdrive_test integral_rover_node
	@echo "Cross-platform serial/UART bridge selftest:"
	@$(PYTHON) integral_serial.py --selftest
	@echo "2-link arm trajectory & reachability selftest:"
	@$(PYTHON) integral_arm.py --selftest
	@echo "Pure-integer 2D SLAM mapper selftest:"
	@$(PYTHON) integral_slam.py --selftest
	@echo "Dynamic Window local planner selftest:"
	@$(PYTHON) integral_dwa.py --selftest
	@echo "Fuzz & fault-injection selftest:"
	@$(PYTHON) integral_fuzz.py --selftest
	@echo "Multilingual voice-intent router selftest:"
	@$(PYTHON) integral_voice.py --selftest
	@echo "Titan OS policy export selftest:"
	@$(PYTHON) integral_titan_export.py --selftest
	@echo "Encrypted cross-device sync selftest:"
	@$(PYTHON) integral_sync.py --selftest
	@echo "Declarative organ pipeline selftest:"
	@$(PYTHON) integral_pipeline.py --selftest
	@echo "Dream consolidation selftest:"
	@$(PYTHON) integral_dream.py --selftest
	@echo "Heartbeat scheduler selftest:"
	@$(PYTHON) integral_scheduler.py --selftest
	@echo "Termux API bridge selftest:"
	@$(PYTHON) integral_termux.py --selftest
	@echo "Ecosystem connect selftest:"
	@$(PYTHON) integral_connect.py --selftest
	@echo "Encrypted vault selftest:"
	@$(PYTHON) integral_vault.py --selftest
	@echo "Signed Nema bridge selftest:"
	@$(PYTHON) integral_nema.py --selftest
	@echo "Terminal glyph selftest:"
	@$(PYTHON) integral_glyph.py --selftest
	@echo "SHA-256 manifest selftest:"
	@$(PYTHON) integral_verify.py --selftest
	@echo "Release-gate invariant audit:"
	@$(PYTHON) integral_audit.py --selftest
	@echo "Self-building micro-skill engine selftest:"
	@$(PYTHON) integral_grow.py --selftest
	@echo "Recursive Self-Improvement (RSI) selftest:"
	@$(PYTHON) integral_rsi.py --selftest
	@echo "LLM skill proposal hook selftest:"
	@$(PYTHON) integral_propose.py --selftest
	@echo "Adversarial skill red-teamer selftest:"
	@$(PYTHON) integral_adversary.py --selftest
	@echo "Autonomous self-evolution pulse selftest:"
	@$(PYTHON) integral_pulse.py --selftest
	@echo "Portable skill genome export/import selftest:"
	@$(PYTHON) integral_genome.py --selftest
	@echo "Evolution report & HTML snapshot selftest:"
	@$(PYTHON) integral_evolve_report.py --selftest
	@echo "Bounded sub-bot spawner selftest:"
	@$(PYTHON) integral_subbot.py --selftest
	@echo "Signed inter-sub-bot message bus selftest:"
	@$(PYTHON) integral_subbot_bus.py --selftest
	@echo "Multi-sub-bot swarm mission selftest:"
	@$(PYTHON) integral_swarm_mission.py --selftest
	@echo "Python robotics safety watchdog parity selftest:"
	@$(PYTHON) integral_watchdog.py --selftest
	@echo "Zero-residue end-to-end showcase selftest:"
	@$(PYTHON) integral_showcase.py --selftest
	@echo "Ecosystem hook (Nema/Kerykon/Zeux) selftest:"
	@$(PYTHON) integral_eco_hook.py --selftest
	@echo "Local HMAC-verified ecosystem daemon selftest:"
	@$(PYTHON) integral_daemon.py --selftest
	@echo "Pre-flight readiness check:"
	@$(PYTHON) integral_preflight.py --selftest

clean:
	rm -f integral_rover_node integral_rover_san integral_diffdrive_test integral_diffdrive_san integral_actuator_test integral_actuator_san integral_pid_test integral_pid_san integral_watchdog_test integral_watchdog_san integral_bridge integral_mcu_firmware integral_fusion_test integral_can_test integral_mcu_node integral_profile_test integral_quad_test integral_stepper_test integral_bridge_san integral_mcu_san integral_fusion_san integral_can_san integral_mcu_node_san integral_profile_san integral_quad_san integral_stepper_san integral_bench
