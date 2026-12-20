#!/usr/bin/env python3
"""Generate the Alfred UI definition."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def label(id, text, size=13, weight="regular", colour="labelColor", **extra):
    return {"id": id, "type": "label", "text": text, "textalign": "left",
            "font": {"size": size, "weight": weight}, "colour": colour, **extra}

def script(mode, arg, asynchronous=False):
    return {"type": "script", "src": "scripts/run", "args": [mode, arg],
            "async": asynchronous}

def link(text, shortcut, action):
    return {"type": "button", "text": text, "bordered": False, "contenttintcolour": "systemBlueColor",
            "shortcut": shortcut,
            "events": [{"triggers": "actioned", "action": action}]}

def column(title, subtitle, view, region=None, extra=None):
    top = {"type": "view", "layout": "inline", "direction": "vertical", "spacing": 3,
           "components": [title, subtitle] + ([extra] if extra else []), "constraints": {"region": "top"}}
    view["constraints"] = {"region": "centre"}
    result = {"type": "view", "layout": "border", "spacing": 10, "components": [top, view]}
    if region:
        result["constraints"] = region
    return result

stop_cell = {"id": "stopCell", "type": "view", "layout": "inline", "direction": "vertical", "spacing": 4, "padding": 8, "cornerradius": 8,
             "components": [label("stopName", "", 15, "semibold", linebreak="truncatetail"),
                            label("stopDetail", "", 11, "regular", "secondaryLabelColor", linebreak="truncatetail")]}
stops = {"id": "stops", "type": "dataview", "cols": 1, "spacing": 4, "padding": 4,
         "placeholder": "No stops to display", "cell": {"height": 64, "root": stop_cell,
                  "init": {"stopCell.background": None,
                           "stopName.colour": "labelColor", "stopDetail.colour": "secondaryLabelColor"},
                  "selected": {"stopCell.background": "alfredSelectedResultBackgroundColor",
                               "stopName.colour": "alfredSelectedResultTextColor",
                               "stopDetail.colour": "alfredSelectedResultTextColor"}},
         "data": {"type": "basic", "src": []},
         "events": [{"triggers": "changed", "action": {**script("arrivals", "{value:stops.selected.code}", True),
                                                 "variables": {"selectedCode": "{value:stops.selected.code}"}}}]}

def arrival_column(prefix, caption):
    return {"type": "view", "layout": "inline", "direction": "vertical", "spacing": 2,
            "constraints": {"size": {"width": 112}}, "components": [
        label(prefix + "Caption", caption, 10, "semibold", "secondaryLabelColor"),
        label(prefix + "Time", "—", 18, "bold"),
        label(prefix + "Load", "—", 11, "regular", "secondaryLabelColor", linebreak="truncatetail"),
        label(prefix + "Type", "—", 11, "regular", "secondaryLabelColor", linebreak="truncatetail")]}

arrival_cell = {"id": "arrivalCell", "type": "view", "layout": "border", "spacing": 8, "padding": 6, "components": [
    label("serviceName", "", 20, "bold", "systemBlueColor",
          linebreak="truncatetail", constraints={"region": "left", "position": "centre", "size": {"width": 86}}),
    {"type": "view", "layout": "inline", "direction": "horizontal", "spacing": 6,
     "constraints": {"region": "centre"}, "components": [
         arrival_column("first", "NEXT"), arrival_column("second", "2ND"), arrival_column("third", "3RD")]}]}
arrivals = {"id": "arrivals", "type": "dataview", "cols": 1, "spacing": 4,
            "select": "", "behaviour": {"selection": {"allowempty": True}},
            "placeholder": "Select a stop to see arrivals",
            "cell": {"height": 96, "root": arrival_cell, "init": {"arrivalCell.background": None}},
            "data": {"type": "basic", "src": []}}

search_field = {"id": "searchField", "type": "textfield", "text": "",
                "placeholder": "Search any bus stop by name, road or code", "focus": True,
                "font": {"size": 18}, "constraints": {"region": "top", "insets": {"top": 24}},
                "textinsets": {"horizontal": 12, "vertical": 10},
                "events": [{"triggers": ["typingstopped", "actioned"],
                            "action": {"type": "script", "src": "scripts/run",
                                       "args": ["search", "{value:searchField.text}", "{var:nearbyStops}"]}}]}

browser_content = {
    "id": "browserPane", "type": "view", "layout": "border", "spacing": 16,
    "shortcuts": [
        {"shortcut": "↑", "action": {"type": "function", "src": "stops", "args": "selectup"}},
        {"shortcut": "↓", "action": {"type": "function", "src": "stops", "args": "selectdown"}},
        {"shortcut": "⌘F", "action": {"type": "json", "src": {"update": {"ids": {"searchField": {"focus": True}}}}}}
    ],
    "components": [
        search_field,
        {"type": "view", "layout": "border", "spacing": 18, "constraints": {"region": "centre"},
         "components": [
             column(label("stopsHeading", "Bus stops", 17, "semibold", "systemBlueColor"),
                    label("stopStatus", "Getting your location…", 11, "regular", "secondaryLabelColor", linebreak="truncatetail"),
                    stops, {"region": "left", "size": {"width": 300}}),
             column(label("arrivalsHeading", "Next arrivals", 17, "semibold"),
                    label("arrivalStatus", "Select a stop", 11, "regular", "secondaryLabelColor", linebreak="truncatetail"),
                    arrivals, {"region": "centre"})]}
    ]}

refresh_action = script("refresh", "{var:selectedCode}", True)
close_action = {"type": "json", "src": {"finish": {}}}
def footer_view(id, components, hidden=False):
    return {"id": id, "type": "view", "layout": "border", "hidden": hidden, "components": [
        {"type": "view", "layout": "inline", "direction": "horizontal", "spacing": 14,
         "constraints": {"region": "right"}, "components": components}]}
browser_footer = footer_view("browserFooter", [
    link("My location ⌘⇧L", "⌘⇧L", script("load", "", True)),
    link("Refresh ⌘R", "⌘R", refresh_action), link("Close Esc", "⎋", close_action)])
browser_content["constraints"] = {"region": "centre"}
browser_footer["constraints"] = {"region": "bottom"}
root = {"type": "view", "layout": "border", "spacing": 16,
        "events": [{"triggers": "launched", "action": script("load", "{var:query}", True)}],
        "components": [browser_content, browser_footer]}

ui = {"variables": {"nearbyStops": "", "selectedCode": "", "searchQuery": ""},
      "bundleid": "local.eddie.sg-bus.ui", "iconpath": "../icon.png",
      "variablesconfig": {"query": {"src": "args[0]", "default": ""},
                          "lta_account_key": {"src": "variable", "scriptenv": True, "default": ""}},
      "window": {"title": "Singapore Bus", "size": {"width": 960, "height": 580},
                 "minsize": {"width": 400, "height": 300}, "padding": 24,
                 "blur": True, "titlebarappearstransparent": True, "fullsizecontentview": True,
                 "titlevisibility": False, "movablebybackground": True, "frameautosave": False, "root": root}}
bundle = ROOT / "Workflow/bus.alfredui"
(bundle / "ui.json").write_text(json.dumps(ui, indent=2, ensure_ascii=False) + "\n")
