---
layout: archive
permalink: /terms/
title: "Visitor privacy"
last_updated: 2026-12-31
analytics: false
---

The map on my homepage counts visits, not individual people. A visit starts when
you open a page after at least 30 minutes without loading another page on this
site. Refreshing a page during that interval extends the same visit.

## What the map shows

Cloudflare estimates your location from your IP address. A campus network or VPN
may put you in a different city. The map does not request GPS access.

I keep daily visit counts by country, region and city, with approximate
coordinates rounded to a tenth of a degree. The database does not store IP
addresses, visitor IDs or browsing histories. The public map and its data feed
show a city only when it has coordinates and at least three visits in the
selected period. Totals include visits that cannot be mapped. Days begin at
midnight UTC.

## Browser settings

The counter stores the time of your last page load in your browser's local
storage under `jw:last-page`. It does not set a tracking cookie. Clearing this
site's data removes the timestamp. The counter skips your visit if you block
local storage or your browser signals Global Privacy Control or Do Not Track.
This page does not run the counter.

## Hosting

[GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages#data-collection)
hosts this site and logs IP addresses for security. Your browser contacts
Cloudflare to send a visit count or load the map totals.
[Cloudflare's service logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/)
may include request details. These logs are separate from the map database.

If you have questions about these statistics, [email me](mailto:{{ site.author.email }}).
