"""Constants for Better Broadlink."""
from enum import StrEnum

DOMAIN = "better_broadlink"

CONF_MAC = "mac"
CONF_DEVTYPE = "devtype"
CONF_MODEL = "model"

ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_NAME = "name"
ATTR_TOGGLE = "toggle"
ATTR_WINDOW = "window"
ATTR_ICON = "icon"
ATTR_IS_ON = "is_on"
ATTR_CODES = "codes"

# How long each press is waited for, in seconds.
DEFAULT_WINDOW = 45
MIN_WINDOW = 10
MAX_WINDOW = 120
# The RM4 Pro drops out of learning mode on its own, without saying so, and Home Assistant's own
# Broadlink integration polls it once a minute on another session; re-arming this often keeps it listening.
REARM_INTERVAL = 10.0
# Between the two presses of an on/off pair, so the second window doesn't open on the tail of the first press.
PAUSE_BETWEEN_PRESSES = 1.5
# How long the Recording sensor says how a recording went before it goes back to Idle, in seconds.
RECORDING_SHOWN_FOR = 60

# How often the remote is asked whether it's still there, in seconds: now and then while it answers, sooner while
# it doesn't (so its entities come back soon after it does). A send that fails or works says so straight away.
CHECK_INTERVAL = 300
CHECK_INTERVAL_OFFLINE = 90

STORAGE_VERSION = 1

# Dispatcher signal, per config entry: a recorded command was added, changed or forgotten.
SIGNAL_COMMANDS = f"{DOMAIN}_commands_{{}}"
# Dispatcher signal, per config entry: the remote stopped answering, or answers again.
SIGNAL_AVAILABLE = f"{DOMAIN}_available_{{}}"


class RecordingStatus(StrEnum):
    """Where a recording is up to, shown by the Recording sensor."""

    IDLE = "idle"
    WAITING = "waiting"
    RECORDED = "recorded"
    NOTHING_HEARD = "nothing_heard"
    CANCELLED = "cancelled"
