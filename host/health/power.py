"""Experimental policy for synthetic host health inputs. No operating system calls."""
from enum import Enum


class Action(Enum):
    NORMAL = "Normal"
    WARN = "Low battery"
    TRIP = "Preventive stop"
    CRITICAL = "Critical battery"
    RETIRE = "Invalidate source session"


def classify(percent, plugged_in, suspending=False):
    if suspending:
        return Action.RETIRE
    if type(percent) is not int or not 0 <= percent <= 100 or type(plugged_in) is not bool:
        raise ValueError("Expected a battery percentage and external power flag")
    if plugged_in:
        return Action.NORMAL
    if percent <= 5:
        return Action.CRITICAL
    if percent <= 10:
        return Action.TRIP
    return Action.WARN if percent <= 20 else Action.NORMAL
