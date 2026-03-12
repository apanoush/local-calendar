#!/bin/python3
#$scripts/append-ics-to-calender.py

# appends ICS file to TSV calendar

import pandas as pd, os, sys, re
from enum import Enum
from datetime import datetime, timedelta
from PIL import Image, ImageFont, ImageDraw

from .datetime_compression import compress_iso_interval, decompress_iso_interval

class Interval(str, Enum):
    future = "future",
    today = "today",
    next_week = "next_week",
    next_month = "next_month",
    past = "past"

class Calendar:

    def __init__(self, filepath: str):

        self.filepath = filepath
        self._assert_filepath()
        self.columns = ["datetime", "event", "location", "category", "description"]
        self.important_columns = self.columns[:3]
        self.df = self._load_csv()

    def _assert_filepath(self) -> None:
        assert os.path.isfile(self.filepath)
        assert os.path.splitext(self.filepath)[-1] == ".tsv"

    def _load_csv(self) -> pd.DataFrame:
        df = pd.read_csv(self.filepath, sep="\t")
        if not all(df.columns == pd.Index(self.columns)):
            print("Columns differ:")
            print(f"From filepath provided: {pd.Index(self.columns)}")
            print(f"Expected: {df.columns}")
            sys.exit()
        return df

    def _decompress_datetime(self, convert_to_datetime:bool = False) -> pd.DataFrame:
        df = self.df.copy()
        df[["start_time", "end_time"]] = pd.DataFrame(df["datetime"].apply(decompress_iso_interval).to_list())

        if convert_to_datetime:
            df["start_time"] = pd.to_datetime(df["start_time"], format="ISO8601")
            df["end_time"] = pd.to_datetime(df["end_time"], errors='coerce')
            df["end_time"] = df["end_time"].fillna(df["start_time"] + pd.Timedelta(hours=1))

        return df

    def print_df(self, interval: Interval | None = None) -> None:
        
        if interval is None:
            df = self.df
        else:
            df = self._apply_interval(interval)

        df = df[self.important_columns]

        with pd.option_context("display.max_columns", 0, "display.max_colwidth", None):
            print(df.fillna("").astype(str))

    def write_df(self) -> None:

        self.df.to_csv(self.filepath, sep="\t", index=False)

    def add_ics_to_df(self, ics_file_path) -> pd.Series:

        event = self._ics_to_series(ics_file_path)
        assert event is not None
        self.df.loc[self.df.shape[0]] = event

        self.sort_df()
        return event
        
    def sort_df(self) -> None:
        self.df = self.df.sort_values(by=self.columns[0])

    def _get_start_times2index(self):
        map_df = self.df.reset_index(names="index")[["index","datetime"]]
        map_df["datetime"] = map_df["datetime"].apply(decompress_iso_interval).apply(lambda x: pd.to_datetime(x[0]))

        map_df = map_df.set_index("datetime")

        return map_df

    def plot_heatmap(self) -> None:
        import calplot
        import matplotlib.pyplot as plt

        plt.rcParams['font.family'] = 'sans-serif'
        plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Liberation Sans', 'Arial']

        import logging
        logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)

        start_times = self._get_start_times2index().index

        df = start_times.value_counts().to_frame(name='value').sort_index()

        df.index.name = 'date'

        today = pd.Timestamp.now().normalize()

        df.loc[today, 'value'] = df['value'].max() 


        calplot.calplot(df["value"], cmap='plasma', edgecolor=None) #YlGn
        plt.show()

    def visualize_calendar(self) -> None:

        #df = self.df
        #df[["start_time", "end_time"]] = pd.DataFrame(df["datetime"].apply(decompress_iso_interval).to_list())

        df = self._decompress_datetime()

        df["start_time"] = pd.to_datetime(df["start_time"], format="ISO8601")
        df["end_time"] = pd.to_datetime(df["end_time"], errors='coerce')
        df["end_time"] = df["end_time"].fillna(df["start_time"] + pd.Timedelta(hours=1))

        from calendar_view.calendar import Calendar
        from calendar_view.core import data
        from calendar_view.core.event import Event
        from PIL import Image
        import io

        config = data.CalendarConfig(
            lang='en',
            title='Sprint 23',
            #dates='2019-09-23 - 2019-09-27',
            show_year=True,
            mode="week",#'working_hours',
            legend=False,
        )

        events = [
            Event('Planning', day='2026-02-23', start='11:00', end='13:00'),
            Event('Demo', day='2026-02-25', start='15:00', end='17:00'),
            Event('Retrospective', day='2026-02-26', start='17:00', end='19:00'),
        ]

        data.validate_config(config)
        data.validate_events(events, config)

        calendar = Calendar.build(config)
        calendar.add_events(events)

        buf = io.BytesIO()
        calendar.save(buf)#"sprint_23.png")
        buf.seek(0)
        opened_img = Image.open(buf)
        opened_img.show()
        

    def _ics_to_series(self, ics_file_path) -> pd.Series | None:

        with open(ics_file_path, 'rb') as f:
            from icalendar import Calendar
            calendar = Calendar.from_ical(f.read())

        event_list = []

        for component in calendar.walk():
            if component.name == "VEVENT":
                event = {
                    'event': str(component.get('summary')),
                    "dtstart": component.get('dtstart').dt,
                    'dtstop': component.get('dtend').dt if component.get('dtend') else None,
                    'location': str(component.get('location', '')),
                    "category": str(component.get("category", "")),
                    'description': str(component.get('description', ''))
                }
                event_list.append(event)

        len_event_list = len(event_list)
        if len_event_list > 1:
            print("Doesn't handle multievent ICS file yet")
            return None
        elif len_event_list == 0:
            print("Didn't find any event in the ICS file")
            return None
        else:
            event = event_list[0]

            #if not (event["dtstart"] != "" and event["dtstop"] != ""):
            #    print("Couldn't find start and end date in ICS file")
            #    return None

            event["datetime"] = compress_iso_interval(event.pop("dtstart"), event.pop("dtstop"))

            event["location"] = re.sub(r'http\S+|www\S+', '', event["location"]).strip()

            event.pop("description")

            return pd.Series(event)

    def _apply_interval(self, interval: Interval) -> pd.DataFrame:

        self.sort_df()

        today = pd.Timestamp.now().normalize()
        date2index = self._get_start_times2index()
        # create date 2 index mapping

        if interval == Interval.future:
            indices = date2index[today:]
        elif interval == Interval.today:
            indices = date2index[today]
        elif interval == Interval.next_week:
            next_week = today + pd.Timedelta(weeks=1)
            indices = date2index[today:next_week]
        elif interval == Interval.next_month:
            next_month = today + pd.Timedelta(weeks=4)
            indices = date2index[today:next_month]
        elif interval == Interval.past:
            indices = date2index[:today]

        return self.df.loc[indices["index"]]
        
    def generate_weekly_image(self, week_start: datetime | None = None, output_path: str | None = None):

        df = self._decompress_datetime(convert_to_datetime=True)

        if week_start is None:
            week_start = datetime.now() - timedelta(days=datetime.now().weekday())
        week_start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)

        week_dates = [week_start + timedelta(days=i) for i in range(7)]
        
        events_by_day = {d.strftime("%Y-%m-%d"): [] for d in week_dates}

        df["start_date"] =df["start_time"].dt.strftime("%Y-%m-%d")
        for _, event in df.iterrows():
            if event["start_date"] in events_by_day:
                events_by_day[event["start_date"]].append(event)

        width, height = 1200, 800
        img = Image.new("RGB", (width, height), color="white")
        draw = ImageDraw.Draw(img)

        try:
            title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
            header_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
        except:
            title_font = ImageFont.load_default()
            header_font = ImageFont.load_default()
            font = ImageFont.load_default()

        draw.rectangle([(0, 0), (width, 60)], fill="#2c3e50")
        title = f"Week of {week_start.strftime('%B %d, %Y')}"
        draw.text((width // 2 - 100, 15), title, fill="white", font=title_font)

        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        col_width = width // 7
        
        for i, (date, day_name) in enumerate(zip(week_dates, day_names)):
            x = i * col_width
            header_color = "#3498db" if i < 5 else "#9b59b6"
            draw.rectangle([(x, 60), (x + col_width, 100)], fill=header_color)
            day_str = f"{day_name}\n{date.strftime('%m/%d')}"
            draw.text((x + 10, 65), day_str, fill="white", font=header_font)

        max_events = max(len(evts) for evts in events_by_day.values())
        row_height = min(60, (height - 120) // max(max_events, 1))

        for i, (date_str, events) in enumerate(events_by_day.items()):
            x = i * col_width
            y = 110
            for event in events:
                bg_color = "#ecf0f1"
                draw.rectangle([(x + 5, y), (x + col_width - 5, y + row_height - 5)], fill=bg_color, outline="#bdc3c7")
                
                time_str = event["start_time"].strftime("%H:%M") + " - " + event["end_time"].strftime("%H:%M") + " " if event["start_time"] else ""
                text = f"{time_str}{event['event'][:15]}"
                draw.text((x + 10, y + 5), text, fill="#2c3e50", font=font)
                
                y += row_height

        for i in range(1, 7):
            draw.line([(i * col_width, 60), (i * col_width, height - 20)], fill="#bdc3c7", width=2)
        draw.line([(0, 60), (width, 60)], fill="#bdc3c7", width=2)
        draw.line([(0, height - 20), (width, height - 20)], fill="#bdc3c7", width=2)

        if output_path is not None:
            img.save(output_path)
            print(f"Weekly calendar saved to: {output_path}")
        img.show()
        #self.open_image(output_path)

