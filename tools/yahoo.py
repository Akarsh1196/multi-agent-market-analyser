"""One place to set up yfinance. Import yf from here, not directly."""

import yfinance as yf

# By default yfinance hides internet problems and returns an empty table, so "no Wi-Fi" would
# look the same as "this stock does not exist". We want the real error.
yf.config.debug.hide_exceptions = False

SOURCE = "Yahoo Finance (yfinance)"
