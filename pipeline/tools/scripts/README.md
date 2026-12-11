# scripts
- `run_pipeline.sh`: cron entry point. Runs bronze → silver → gold → maintenance, with a lock against overlapping runs, stops on the first failure, and pushes metrics to the Pushgateway.
