.PHONY: install lint test eval web run deploy-cloud-run deploy-agent-engine tf-validate tf-plan

install:
	python3 -m pip install -e ".[dev]"

lint:
	ruff check mk2_coach tests agent.py

test:
	pytest tests/test_unit.py -v

eval:
	adk eval mk2_coach eval/mk2_coach.evalset.json --config_file_path eval/test_config.json --print_detailed_results
	pytest tests/test_eval.py -v

web:
	adk web --trace_to_cloud .

run:
	adk run mk2_coach

deploy-cloud-run:
	adk deploy cloud_run \
		--project=$${GOOGLE_CLOUD_PROJECT} \
		--region=$${GOOGLE_CLOUD_LOCATION:-us-central1} \
		--service_name=mk2-kombat-coach \
		--trace_to_cloud \
		mk2_coach

deploy-agent-engine:
	python3 -m mk2_coach.deploy \
		--project=$${GOOGLE_CLOUD_PROJECT} \
		--location=$${GOOGLE_CLOUD_LOCATION:-us-central1} \
		--staging-bucket=$${AGENT_STAGING_BUCKET}

tf-validate:
	cd infra/terraform && terraform init -backend=false && terraform validate

tf-plan:
	cd infra/terraform && terraform init && terraform plan
