# Workplace — Resource Booking

A simple responsive interface prototype for planning and booking shared workplace resources.

## Project screens

- **Overview** — weekly schedule, booking summary, upcoming bookings and resource availability.
- **Calendar** — weekly availability and a form for creating a booking.
- **Resources** — a list of shared rooms and equipment, with search, add, edit and delete actions.

## Requirements covered

- Calendar for checking resource availability and making reservations.
- Booking form with resource, date, time and participant fields.
- Conflict validation to prevent overlapping bookings for the same resource.
- In-app demo notifications after a booking is created.
- Calendar synchronization demo action and visible sync status.
- Resource management with an assigned responsible person.
- Responsive desktop and mobile layouts.

## Run locally

1. Extract the ZIP archive.
2. Open `index.html` in Chrome, Edge or Firefox.
3. No installation, build step, external library or internet connection is required.

The styles and JavaScript are included directly in `index.html`, so the page does not depend on separate CSS or JS files.

## Figma / Pixso design files

The `Design` folder contains editable vector layouts (`.svg`) for the desktop dashboard, mobile layout and resource management screen. Import an SVG into Figma or Pixso to use it as a vector design reference. PNG previews are included for quick viewing.

## Publish on GitHub

1. Create a public GitHub repository.
2. Upload `index.html`, `README.md` and the complete `Design` folder to the repository root.
3. To publish the prototype as a website, open **Settings → Pages**.
4. Select **Deploy from a branch**, choose `main` and `/ (root)`, then save.

## Prototype limitations

This is a front-end educational prototype. Booking data is stored in the current browser using local storage; it is not shared between users. Notifications are displayed inside the interface only. The sync button demonstrates the interaction and status message, but it does not connect to Google Calendar, Outlook or another external service. A real multi-user service would require a backend, authentication and external calendar/notification integrations.
