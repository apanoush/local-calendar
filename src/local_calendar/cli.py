from .calendar import Calendar, Interval
from .config import Config
import typer
from typing import Annotated

def load_calendar():
    config = Config()
    return Calendar(filepath=config.CALENDAR_PATH)

def ask_user_permission() -> bool:
    print("Enter y or yes to accept:", end=" ")
    usrip = input().strip().lower()
    if usrip == "yes" or usrip == "y":
        return True
    else: return False

app = typer.Typer()

@app.command("print")
def print_df(interval: Annotated[Interval | None, typer.Argument(help="Time interval to filter the calendar")] = None):
    cal = load_calendar()
    cal.print_df(interval)

@app.command("append-ics-to-calendar")
def add_ics_to_calendar(
        ics_filepath: Annotated[str, typer.Argument(help="ICS filepath")]
    ):
    cal = load_calendar()
    event= cal.add_ics_to_df(ics_filepath)
    print(event)
    if ask_user_permission():
        cal.write_df()

@app.command("visualize")
def visualize():

    cal = load_calendar()
    cal.generate_weekly_image()

@app.command("heatmap")
def heatmap():

    cal = load_calendar()
    cal.plot_heatmap()

@app.command("sort")
def sort_df():

    cal = load_calendar()
    cal.sort_df()
    cal.write_df()
