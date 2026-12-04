"""
Bus Ticket Reservation & Seat Selection System  (Travel & Transportation)
-------------------------------------------------------------------------
Widgets used : Label, Entry, ttk.Combobox (Origin, Destination, Bus Type),
               Button grid for seats (Green = Free, Red = Booked),
               ttk.Treeview (Booked Passengers), messagebox
Database     : SQLite  ->  routes, buses, bookings
Run          : python main.py
"""

import os
import random
import sqlite3
import tkinter as tk
from datetime import datetime, date, timedelta
from tkinter import ttk, messagebox, simpledialog

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bus_reservation.db")

COLOR_FREE = "#2ecc71"      # green
COLOR_BOOKED = "#e74c3c"    # red
COLOR_SELECTED = "#f1c40f"  # yellow (chosen by current user, not yet booked)


# ----------------------------------------------------------------------------
# DATABASE
# ----------------------------------------------------------------------------
def get_conn():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS routes(
            route_id        INTEGER PRIMARY KEY AUTOINCREMENT,
            source          TEXT NOT NULL,
            destination     TEXT NOT NULL,
            departure_time  TEXT NOT NULL,
            fare            REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS buses(
            bus_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            route_id     INTEGER NOT NULL,
            bus_type     TEXT NOT NULL,
            total_seats  INTEGER NOT NULL,
            FOREIGN KEY(route_id) REFERENCES routes(route_id)
        );
        CREATE TABLE IF NOT EXISTS bookings(
            ticket_pnr      TEXT PRIMARY KEY,
            bus_id          INTEGER NOT NULL,
            passenger_name  TEXT NOT NULL,
            seat_no         INTEGER NOT NULL,
            booking_date    TEXT NOT NULL,
            journey_date    TEXT NOT NULL,
            fare_paid       REAL NOT NULL,
            FOREIGN KEY(bus_id) REFERENCES buses(bus_id),
            UNIQUE(bus_id, journey_date, seat_no)
        );
        """
    )

    # Seed sample data only once
    if cur.execute("SELECT COUNT(*) FROM routes").fetchone()[0] == 0:
        cities = ["Bengaluru", "Mysuru", "Mangaluru", "Hubballi", "Vijayapura", "Davanagere"]
        base_fare = {
            ("Bengaluru", "Mysuru"): 250, ("Bengaluru", "Mangaluru"): 600,
            ("Bengaluru", "Hubballi"): 650, ("Bengaluru", "Vijayapura"): 900,
            ("Bengaluru", "Davanagere"): 450, ("Mysuru", "Mangaluru"): 400,
            ("Hubballi", "Vijayapura"): 350, ("Hubballi", "Davanagere"): 250,
        }
        # (bus_type, departure time, total seats, fare multiplier)
        services = [
            ("Ordinary", "06:00", 40, 1.0),
            ("Express", "10:30", 40, 1.2),
            ("Volvo AC", "14:00", 36, 1.8),
            ("AC Sleeper", "22:00", 30, 2.2),
        ]
        for (a, b), fare in base_fare.items():
            for src, dst in ((a, b), (b, a)):   # both directions
                for bus_type, dep, seats, mult in services:
                    cur.execute(
                        "INSERT INTO routes(source,destination,departure_time,fare) VALUES(?,?,?,?)",
                        (src, dst, dep, round(fare * mult)),
                    )
                    rid = cur.lastrowid
                    cur.execute(
                        "INSERT INTO buses(route_id,bus_type,total_seats) VALUES(?,?,?)",
                        (rid, bus_type, seats),
                    )
    conn.commit()
    conn.close()


# ----------------------------------------------------------------------------
# APPLICATION
# ----------------------------------------------------------------------------
class BusApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Bus Ticket Reservation & Seat Selection System")
        self.geometry("1200x720")
        self.minsize(1100, 680)
        self.configure(bg="#ecf0f1")

        self.selected_bus = None      # dict with bus details
        self.selected_seats = set()   # seats picked in this session
        self.booked_seats = set()
        self.seat_buttons = {}

        self.build_ui()
        self.load_cities()

    # ------------------------------------------------------------------ UI
    def build_ui(self):
        tk.Label(self, text="🚌  Bus Ticket Reservation & Seat Selection System",
                 font=("Segoe UI", 18, "bold"), bg="#2c3e50", fg="white", pady=10
                 ).pack(fill="x")

        # ---------- Search panel
        search = tk.LabelFrame(self, text=" Search Bus ", font=("Segoe UI", 10, "bold"),
                               bg="#ecf0f1", padx=10, pady=8)
        search.pack(fill="x", padx=10, pady=(8, 4))

        tk.Label(search, text="Origin:", bg="#ecf0f1").grid(row=0, column=0, padx=5)
        self.cb_origin = ttk.Combobox(search, state="readonly", width=16)
        self.cb_origin.grid(row=0, column=1, padx=5)

        tk.Label(search, text="Destination:", bg="#ecf0f1").grid(row=0, column=2, padx=5)
        self.cb_dest = ttk.Combobox(search, state="readonly", width=16)
        self.cb_dest.grid(row=0, column=3, padx=5)

        tk.Label(search, text="Bus Service Type:", bg="#ecf0f1").grid(row=0, column=4, padx=5)
        self.cb_type = ttk.Combobox(search, state="readonly", width=14,
                                    values=["All", "Ordinary", "Express", "Volvo AC", "AC Sleeper"])
        self.cb_type.current(0)
        self.cb_type.grid(row=0, column=5, padx=5)

        tk.Label(search, text="Journey Date (YYYY-MM-DD):", bg="#ecf0f1").grid(row=0, column=6, padx=5)
        self.ent_date = tk.Entry(search, width=12)
        self.ent_date.insert(0, (date.today() + timedelta(days=1)).isoformat())
        self.ent_date.grid(row=0, column=7, padx=5)

        tk.Button(search, text="Search Buses", bg="#2980b9", fg="white",
                  font=("Segoe UI", 9, "bold"), command=self.search_buses
                  ).grid(row=0, column=8, padx=10)

        # ---------- Body: left (buses + seats) / right (booking + passengers)
        body = tk.Frame(self, bg="#ecf0f1")
        body.pack(fill="both", expand=True, padx=10, pady=4)

        left = tk.Frame(body, bg="#ecf0f1")
        left.pack(side="left", fill="both", expand=True)
        right = tk.Frame(body, bg="#ecf0f1")
        right.pack(side="right", fill="both", expand=True, padx=(10, 0))

        # Available buses
        bus_box = tk.LabelFrame(left, text=" Available Buses (select one) ",
                                font=("Segoe UI", 10, "bold"), bg="#ecf0f1")
        bus_box.pack(fill="x")
        cols = ("bus_id", "type", "route", "departure", "fare", "seats")
        self.tv_buses = ttk.Treeview(bus_box, columns=cols, show="headings", height=5)
        for c, t, w in (("bus_id", "Bus ID", 55), ("type", "Type", 90), ("route", "Route", 200),
                        ("departure", "Departure", 80), ("fare", "Fare (₹)", 70),
                        ("seats", "Seats", 60)):
            self.tv_buses.heading(c, text=t)
            self.tv_buses.column(c, width=w, anchor="center")
        self.tv_buses.pack(fill="x", padx=5, pady=5)
        self.tv_buses.bind("<<TreeviewSelect>>", self.on_bus_selected)

        # Seat map
        seat_box = tk.LabelFrame(left, text=" Seat Selection ", font=("Segoe UI", 10, "bold"),
                                 bg="#ecf0f1")
        seat_box.pack(fill="both", expand=True, pady=6)

        legend = tk.Frame(seat_box, bg="#ecf0f1")
        legend.pack(pady=4)
        for txt, col in (("Free", COLOR_FREE), ("Booked", COLOR_BOOKED), ("Selected", COLOR_SELECTED)):
            tk.Label(legend, text="   ", bg=col, relief="ridge").pack(side="left", padx=(10, 2))
            tk.Label(legend, text=txt, bg="#ecf0f1").pack(side="left")

        tk.Label(seat_box, text="[ DRIVER ]", bg="#95a5a6", fg="white", width=14
                 ).pack(pady=(4, 2))
        self.seat_frame = tk.Frame(seat_box, bg="#ecf0f1")
        self.seat_frame.pack(pady=4)
        self.lbl_info = tk.Label(seat_box, text="Search and select a bus to view seats.",
                                 bg="#ecf0f1", font=("Segoe UI", 10, "italic"))
        self.lbl_info.pack(pady=4)

        # Booking form
        form = tk.LabelFrame(right, text=" Passenger Details ", font=("Segoe UI", 10, "bold"),
                             bg="#ecf0f1", padx=10, pady=8)
        form.pack(fill="x")
        tk.Label(form, text="Passenger Name:", bg="#ecf0f1").grid(row=0, column=0, sticky="w", pady=3)
        self.ent_name = tk.Entry(form, width=30)
        self.ent_name.grid(row=0, column=1, padx=8, pady=3)
        tk.Label(form, text="Selected Seats:", bg="#ecf0f1").grid(row=1, column=0, sticky="w", pady=3)
        self.lbl_seats = tk.Label(form, text="-", bg="#ecf0f1", font=("Segoe UI", 10, "bold"))
        self.lbl_seats.grid(row=1, column=1, sticky="w", padx=8)
        tk.Label(form, text="Total Fare (₹):", bg="#ecf0f1").grid(row=2, column=0, sticky="w", pady=3)
        self.lbl_total = tk.Label(form, text="0", bg="#ecf0f1", font=("Segoe UI", 10, "bold"))
        self.lbl_total.grid(row=2, column=1, sticky="w", padx=8)

        btns = tk.Frame(form, bg="#ecf0f1")
        btns.grid(row=3, column=0, columnspan=2, pady=8)
        tk.Button(btns, text="Book Ticket", bg="#27ae60", fg="white", width=12,
                  font=("Segoe UI", 9, "bold"), command=self.book_ticket).pack(side="left", padx=4)
        tk.Button(btns, text="Clear Selection", bg="#7f8c8d", fg="white", width=12,
                  command=self.clear_selection).pack(side="left", padx=4)

        # Booked passengers
        pass_box = tk.LabelFrame(right, text=" Booked Passengers (this bus & date) ",
                                 font=("Segoe UI", 10, "bold"), bg="#ecf0f1")
        pass_box.pack(fill="both", expand=True, pady=8)
        pcols = ("pnr", "name", "seat", "jdate", "fare")
        self.tv_pass = ttk.Treeview(pass_box, columns=pcols, show="headings", height=12)
        for c, t, w in (("pnr", "Ticket PNR", 110), ("name", "Passenger", 140),
                        ("seat", "Seat", 50), ("jdate", "Journey Date", 90),
                        ("fare", "Fare Paid", 70)):
            self.tv_pass.heading(c, text=t)
            self.tv_pass.column(c, width=w, anchor="center")
        sb = ttk.Scrollbar(pass_box, orient="vertical", command=self.tv_pass.yview)
        self.tv_pass.configure(yscrollcommand=sb.set)
        self.tv_pass.pack(side="left", fill="both", expand=True, padx=(5, 0), pady=5)
        sb.pack(side="left", fill="y", pady=5)

        tk.Button(right, text="Update Passenger Name", bg="#2980b9", fg="white",
                  font=("Segoe UI", 9, "bold"), command=self.update_passenger
                  ).pack(anchor="e", pady=(0, 4))

        tk.Button(right, text="Cancel Selected Ticket", bg="#c0392b", fg="white",
                  font=("Segoe UI", 9, "bold"), command=self.cancel_ticket).pack(anchor="e")

    # --------------------------------------------------------------- DATA
    def load_cities(self):
        conn = get_conn()
        src = [r[0] for r in conn.execute("SELECT DISTINCT source FROM routes ORDER BY source")]
        dst = [r[0] for r in conn.execute("SELECT DISTINCT destination FROM routes ORDER BY destination")]
        conn.close()
        self.cb_origin["values"] = src
        self.cb_dest["values"] = dst

    def validate_date(self):
        txt = self.ent_date.get().strip()
        try:
            d = datetime.strptime(txt, "%Y-%m-%d").date()
        except ValueError:
            messagebox.showerror("Invalid Date", "Enter journey date as YYYY-MM-DD.")
            return None
        if d < date.today():
            messagebox.showerror("Invalid Date", "Journey date cannot be in the past.")
            return None
        return d.isoformat()

    def search_buses(self):
        origin, dest, btype = self.cb_origin.get(), self.cb_dest.get(), self.cb_type.get()
        if not origin or not dest:
            messagebox.showwarning("Missing Input", "Please select Origin and Destination.")
            return
        if origin == dest:
            messagebox.showwarning("Invalid Route", "Origin and Destination cannot be the same.")
            return
        if self.validate_date() is None:
            return

        sql = ("SELECT b.bus_id, b.bus_type, r.source, r.destination, r.departure_time, "
               "r.fare, b.total_seats FROM buses b JOIN routes r ON b.route_id = r.route_id "
               "WHERE r.source=? AND r.destination=?")
        params = [origin, dest]
        if btype != "All":
            sql += " AND b.bus_type=?"
            params.append(btype)
        sql += " ORDER BY r.departure_time"

        conn = get_conn()
        rows = conn.execute(sql, params).fetchall()
        conn.close()

        self.tv_buses.delete(*self.tv_buses.get_children())
        self.reset_seat_area()
        if not rows:
            messagebox.showinfo("No Buses", "No buses found for the selected route/type.")
            return
        for bid, bt, s, d, dep, fare, seats in rows:
            self.tv_buses.insert("", "end", values=(bid, bt, f"{s} → {d}", dep, int(fare), seats))

    def on_bus_selected(self, _event=None):
        sel = self.tv_buses.selection()
        if not sel:
            return
        v = self.tv_buses.item(sel[0], "values")
        self.selected_bus = {
            "bus_id": int(v[0]), "type": v[1], "route": v[2],
            "departure": v[3], "fare": float(v[4]), "seats": int(v[5]),
        }
        if self.validate_date() is None:
            return
        self.selected_seats.clear()
        self.refresh_seats()

    def reset_seat_area(self):
        self.selected_bus = None
        self.selected_seats.clear()
        self.booked_seats.clear()
        for w in self.seat_frame.winfo_children():
            w.destroy()
        self.seat_buttons.clear()
        self.tv_pass.delete(*self.tv_pass.get_children())
        self.lbl_info.config(text="Select a bus to view seats.")
        self.update_summary()

    # --------------------------------------------------------- SEAT GRID
    def refresh_seats(self):
        """Reload booked seats from DB and redraw the seat grid + passenger table."""
        if not self.selected_bus:
            return
        jdate = self.ent_date.get().strip()
        bus = self.selected_bus

        conn = get_conn()
        rows = conn.execute(
            "SELECT ticket_pnr, passenger_name, seat_no, journey_date, fare_paid "
            "FROM bookings WHERE bus_id=? AND journey_date=? ORDER BY seat_no",
            (bus["bus_id"], jdate)).fetchall()
        conn.close()

        self.booked_seats = {r[2] for r in rows}
        self.tv_pass.delete(*self.tv_pass.get_children())
        for r in rows:
            self.tv_pass.insert("", "end", values=(r[0], r[1], r[2], r[3], int(r[4])))

        for w in self.seat_frame.winfo_children():
            w.destroy()
        self.seat_buttons.clear()

        # 2 + 2 layout with an aisle in the middle
        total = bus["seats"]
        for n in range(1, total + 1):
            row = (n - 1) // 4
            pos = (n - 1) % 4
            col = pos if pos < 2 else pos + 1     # column 2 = aisle
            btn = tk.Button(self.seat_frame, text=str(n), width=4, height=1,
                            font=("Segoe UI", 9, "bold"), fg="white",
                            command=lambda s=n: self.toggle_seat(s))
            btn.grid(row=row, column=col, padx=3, pady=3)
            self.seat_buttons[n] = btn
        tk.Label(self.seat_frame, text="  ", bg="#ecf0f1").grid(row=0, column=2)
        self.paint_seats()

        free = total - len(self.booked_seats)
        self.lbl_info.config(
            text=f"{bus['type']} | {bus['route']} | {bus['departure']} | "
                 f"{jdate} | Free seats: {free}/{total}")
        self.update_summary()

    def paint_seats(self):
        for n, btn in self.seat_buttons.items():
            if n in self.booked_seats:
                btn.config(bg=COLOR_BOOKED, activebackground=COLOR_BOOKED)
            elif n in self.selected_seats:
                btn.config(bg=COLOR_SELECTED, activebackground=COLOR_SELECTED, fg="black")
            else:
                btn.config(bg=COLOR_FREE, activebackground=COLOR_FREE, fg="white")

    def toggle_seat(self, seat):
        if seat in self.booked_seats:
            messagebox.showwarning("Seat Booked", f"Seat {seat} is already booked.")
            return
        if seat in self.selected_seats:
            self.selected_seats.remove(seat)
        else:
            if len(self.selected_seats) >= 6:
                messagebox.showinfo("Limit", "You can select a maximum of 6 seats per booking.")
                return
            self.selected_seats.add(seat)
        self.paint_seats()
        self.update_summary()

    def update_summary(self):
        seats = sorted(self.selected_seats)
        self.lbl_seats.config(text=", ".join(map(str, seats)) if seats else "-")
        fare = self.selected_bus["fare"] if self.selected_bus else 0
        self.lbl_total.config(text=str(int(fare * len(seats))))

    def clear_selection(self):
        self.selected_seats.clear()
        self.paint_seats()
        self.update_summary()

    # ----------------------------------------------------------- BOOKING
    @staticmethod
    def new_pnr(conn):
        while True:
            pnr = "PNR" + "".join(random.choices("0123456789", k=7))
            if not conn.execute("SELECT 1 FROM bookings WHERE ticket_pnr=?", (pnr,)).fetchone():
                return pnr

    def book_ticket(self):
        if not self.selected_bus:
            messagebox.showwarning("No Bus", "Please select a bus first.")
            return
        jdate = self.validate_date()
        if jdate is None:
            return
        name = self.ent_name.get().strip()
        if not name:
            messagebox.showwarning("Missing Name", "Enter passenger name.")
            return
        if not all(ch.isalpha() or ch in " .'" for ch in name):
            messagebox.showwarning("Invalid Name", "Name should contain only letters.")
            return
        if not self.selected_seats:
            messagebox.showwarning("No Seat", "Select at least one seat (green).")
            return

        seats = sorted(self.selected_seats)
        fare = self.selected_bus["fare"]
        total = int(fare * len(seats))
        if not messagebox.askyesno(
                "Confirm Booking",
                f"Passenger : {name}\nBus       : {self.selected_bus['type']} "
                f"({self.selected_bus['route']})\nDate      : {jdate}\n"
                f"Seats     : {', '.join(map(str, seats))}\nTotal Fare: ₹{total}\n\nConfirm booking?"):
            return

        conn = get_conn()
        pnrs = []
        try:
            for s in seats:
                pnr = self.new_pnr(conn)
                conn.execute(
                    "INSERT INTO bookings(ticket_pnr,bus_id,passenger_name,seat_no,"
                    "booking_date,journey_date,fare_paid) VALUES(?,?,?,?,?,?,?)",
                    (pnr, self.selected_bus["bus_id"], name, s,
                     datetime.now().strftime("%Y-%m-%d %H:%M:%S"), jdate, fare))
                pnrs.append(pnr)
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            messagebox.showerror("Booking Failed", "One of the seats was just booked by someone else.")
            self.selected_seats.clear()
            self.refresh_seats()
            return
        finally:
            conn.close()

        messagebox.showinfo("Booking Successful",
                            f"Ticket booked for {name}!\nSeats: {', '.join(map(str, seats))}\n"
                            f"PNR(s): {', '.join(pnrs)}\nTotal paid: ₹{total}")
        self.selected_seats.clear()
        self.ent_name.delete(0, "end")
        self.refresh_seats()

    def cancel_ticket(self):
        sel = self.tv_pass.selection()
        if not sel:
            messagebox.showwarning("Select Ticket", "Select a passenger row to cancel.")
            return
        pnr, name, seat = self.tv_pass.item(sel[0], "values")[:3]
        if messagebox.askyesno("Cancel Ticket", f"Cancel ticket {pnr} (Seat {seat}) of {name}?"):
            conn = get_conn()
            conn.execute("DELETE FROM bookings WHERE ticket_pnr=?", (pnr,))
            conn.commit()
            conn.close()
            messagebox.showinfo("Cancelled", f"Ticket {pnr} cancelled.")
            self.refresh_seats()

    def update_passenger(self):
        sel = self.tv_pass.selection()
        if not sel:
            messagebox.showwarning("Select Ticket", "Select a passenger row to update.")
            return
        pnr, old_name = self.tv_pass.item(sel[0], "values")[:2]
        new_name = simpledialog.askstring("Update Passenger", f"New name for {pnr}:",
                                          initialvalue=old_name, parent=self)
        if new_name is None:
            return
        new_name = new_name.strip()
        if not new_name or not all(ch.isalpha() or ch in " .'" for ch in new_name):
            messagebox.showwarning("Invalid Name", "Name should contain only letters.")
            return
        conn = get_conn()
        conn.execute("UPDATE bookings SET passenger_name=? WHERE ticket_pnr=?", (new_name, pnr))
        conn.commit()
        conn.close()
        messagebox.showinfo("Updated", f"Ticket {pnr} updated.")
        self.refresh_seats()


if __name__ == "__main__":
    init_db()
    BusApp().mainloop()
