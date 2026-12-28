"""Output formatters for Things task data."""

import csv
from io import StringIO
from xml.dom import minidom
import xml.etree.ElementTree as ETree
from xml.etree.ElementTree import Element, SubElement


_GANTT_SETTINGS = (
    "  dateFormat  YYYY-MM-DD\n"
    "  axisFormat  %d.%m.\n"
    "  todayMarker off\n"
    "  title       Things To-Dos"
)

GANTT_INIT = (
    "%%{init: {'theme':'base','themeVariables':{"
    "'fontFamily':'-apple-system, Helvetica, Arial, sans-serif',"
    "'primaryColor':'#f5f5f4','primaryTextColor':'#1c1917',"
    "'primaryBorderColor':'#a8a29e','lineColor':'#a8a29e',"
    "'gridColor':'#e7e5e4','taskBkgColor':'#e7e5e4',"
    "'taskBorderColor':'#a8a29e','taskTextColor':'#1c1917',"
    "'taskTextOutsideColor':'#44403c','activeTaskBkgColor':'#d6d3d1',"
    "'activeTaskBorderColor':'#78716c','doneTaskBkgColor':'#fafaf9',"
    "'doneTaskBorderColor':'#d6d3d1','critBkgColor':'#fee2e2',"
    "'critBorderColor':'#fca5a5','todayLineColor':'transparent'},"
    "'gantt':{'useWidth':1400,'barHeight':26,'barGap':8,'topPadding':70,"
    "'leftPadding':180,'gridLineStartPadding':40,'fontSize':14,"
    "'sectionFontSize':15,'axisFormat':'%d.%m.','topAxis':false}}}%%"
)


def gantt_dumps(tasks, array=None):
    """Convert tasks into a mermaid-js Gantt chart."""
    result = ""
    if array is None:
        array = {}
    for task in tasks:
        _gantt_add_task(task, array)
        gantt_dumps(task.get("items", []), array)
    for group in array:
        result += f"  section {group}\n"
        for item in array[group]:
            result += item
    return f"{GANTT_INIT}\ngantt\n{_GANTT_SETTINGS}\n{result}"


def _gantt_add_task(task, array):
    """Add a task to a mermaid-js Gantt chart."""
    context = (
        task.get("project_title", None)
        or task.get("area_title", None)
        or task.get("heading_title", None)
        or task.get("start", None)
        or ""
    )
    title = task["title"].replace(":", " ")
    start = task.get("start_date")
    deadline = task.get("deadline") or "1h"
    if not start and deadline != "1h":
        start = deadline
    if start == deadline:
        deadline = "1h"
    if deadline == "1h":
        visual = ":milestone"
    else:
        visual = ":active"
    if start and not task.get("stop_date"):
        if context not in array:
            array[context] = []
        if not "".join(s for s in array[context] if title.lower() in s.lower()):
            array[context].append(f"    {title} {visual}, {start}, {deadline}\n")


def csv_dumps(tasks):
    """Convert tasks into CSV."""
    fieldnames = []
    _csv_header(tasks, fieldnames)
    if "items" in fieldnames:
        fieldnames.remove("items")
    if "checklist" in fieldnames:
        fieldnames.remove("checklist")
    fieldnames.sort()  # Order depends on fields discovered above

    output = StringIO()
    writer = csv.DictWriter(
        output, fieldnames=fieldnames, delimiter=";", escapechar="\\"
    )
    writer.writeheader()
    _csv_converter(tasks, writer)
    return output.getvalue()


def _csv_header(tasks, fieldnames):
    """Collect task field names for the CSV header."""
    for task in tasks:
        fieldnames.extend(field for field in task if field not in fieldnames)
        _csv_header(task.get("items", []), fieldnames)


def _csv_converter(tasks, writer):
    """Write task rows and their nested items to CSV."""
    if tasks is True:
        return
    for task in tasks:
        _csv_converter(task.get("items", []), writer)
        task.pop("items", [])
        _csv_converter(task.get("checklist", []), writer)
        task.pop("checklist", [])
        writer.writerow(task)


def opml_dumps(tasks):
    """Convert tasks into OPML."""
    top = Element("opml")
    head = SubElement(top, "head")
    SubElement(head, "title").text = "Things 3 Database"
    body = SubElement(top, "body")
    _opml_convert(tasks, body)
    return minidom.parseString(ETree.tostring(top)).toprettyxml(indent="   ")


def _opml_convert(tasks, top):
    """Add tasks as OPML outline elements."""
    if tasks is True:
        return
    for task in tasks:
        area = SubElement(top, "outline")
        text = task["title"]
        if task.get("start_date"):
            text = f"{text} (Scheduled: {task['start_date']})"
        elif task.get("start"):
            text = f"{text} ({task['start']})"
        area.set("text", text)
        _opml_convert(task.get("items", []), area)
        task.pop("items", [])
        _opml_convert(task.get("checklist", []), area)
        task.pop("checklist", [])


def txt_dumps(tasks, indentation="", result=""):
    """Render selected tasks as an indented text tree."""
    if tasks is True:
        return result
    for task in tasks:
        title = task["title"]
        notes = task.get("notes") or ""
        context = (
            task.get("project_title", None)
            or task.get("area_title", None)
            or task.get("heading_title", None)
            or task.get("start", None)
        )
        start = task.get("start_date", None)
        details = " | ".join(filter(None, [start, context]))
        result = result + f"{indentation}- {title} ({details})\n"
        new_indentation = indentation + "  "
        if notes:
            result += "".join(
                f"{new_indentation}{line}\n" for line in notes.split("\n")
            )
        result = txt_dumps(task.get("items", []), new_indentation, result)
        task.pop("items", [])
        result = txt_dumps(task.get("checklist", []), new_indentation, result)
    return result
