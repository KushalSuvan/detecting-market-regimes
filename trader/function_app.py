"""Azure Functions entry point: one trading cycle every hour."""

import azure.functions as func

app = func.FunctionApp()


# NCRONTAB has six fields: second minute hour day month weekday.
# "0 1 * * * *" = one minute past every hour, so the last hourly bar is final.
@app.timer_trigger(schedule="0 1 * * * *", arg_name="timer", run_on_startup=False)
def hourly_cycle(timer: func.TimerRequest) -> None:
    from trader.azure_entry import run_once

    run_once()
