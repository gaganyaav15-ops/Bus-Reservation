Bus Ticket Reservation & Seat Selection System (Python Tkinter + SQLite)

HOW TO RUN (VS Code)
1. Unzip the folder, open it in VS Code (File > Open Folder).
2. Open main.py and press the Run button (or terminal: python main.py).
No extra installs needed - tkinter and sqlite3 come with Python.
The database (bus_reservation.db) is created automatically with sample routes.

TABLES
routes(route_id PK, source, destination, departure_time, fare)
buses(bus_id PK, route_id FK, bus_type, total_seats)
bookings(ticket_pnr PK, bus_id FK, passenger_name, seat_no, booking_date, journey_date, fare_paid)

USAGE
Choose Origin, Destination, Bus Type, Journey Date -> Search Buses -> select a bus ->
click green seats (turn yellow) -> enter passenger name -> Book Ticket.
Red = booked. Select a row in Booked Passengers and click Cancel to free a seat.
Select a row in Booked Passengers and click Update Passenger Name to correct a name (UPDATE query).
