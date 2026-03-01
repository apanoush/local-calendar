from datetime import datetime

def compress_iso_interval(start_val, end_val):
    """
    Converts two dates into a compressed ISO interval: 'START/END_SHORTHAND'
    Example: 2026-02-23T10:15:00/11:15:00
    """
    # 1. Ensure we have datetime objects (handling ICS compact format)
    #def to_dt(val):
    #    if isinstance(val, str):
    #        clean = val.replace('-', '').replace(':', '')
    #        return datetime.strptime(clean, "%Y%m%dT%H%M%S")
    #    return val

    #s = to_dt(start_val)
    #e = to_dt(end_val)

    s = start_val
    e = end_val

    start_iso = s.isoformat(timespec='minutes')

    if e is None: return start_iso

    # 2. Logic for "Inheritance" (Shorthand)
    # Case 1: Different Year -> Full ISO for both
    if s.year != e.year:
        return f"{start_iso}/{e.isoformat(timespec='minutes')}"

    # Case 2: Same Year, different Month/Day -> /MM-DDTHH:MM:SS
    if s.date() != e.date():
        # Returns the month-day and time (e.g., /03-14T12:00:00)
        return f"{start_iso}/{e.strftime('%m-%dT%H:%M')}" #:%S

    # Case 3: Same Day -> /HH:MM:SS
    # Only the time is needed if the date is identical
    return f"{start_iso}/{e.strftime('%H:%M')}" #:%S

def decompress_iso_interval(interval_str):
    """
    Reverses the compressed ISO interval.
    Example: '2026-02-23T10:15:00/12:15:00' -> ('2026-02-23T10:15:00', '2026-02-23T12:15:00')
    """
    if '/' not in interval_str:
        return interval_str, None

    start_str, end_shorthand = interval_str.split('/')
    
    # 1. Parse the full start string to get context
    # We replace Z with +00:00 for standard ISO parsing if needed
    start_dt = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
    
    # 2. Reconstruct the end string based on content
    # Case A: Shorthand is just time (e.g., "12:15:00" or "T12:15")
    if ':' in end_shorthand and '-' not in end_shorthand:
        # Inherit the date from the start
        date_prefix = start_dt.date().isoformat()
        # Ensure 'T' separator exists
        time_part = end_shorthand if 'T' in end_shorthand else f"T{end_shorthand}"
        end_full = f"{date_prefix}{time_part}"

    # Case B: Shorthand is Month-Day + Time (e.g., "03-14T12:00:00")
    elif len(end_shorthand.split('T')[0]) <= 5: # "03-14" is 5 chars
        # Inherit the year from the start
        end_full = f"{start_dt.year}-{end_shorthand}"

    # Case C: Full ISO string already provided
    else:
        end_full = end_shorthand

    return start_str, end_full
