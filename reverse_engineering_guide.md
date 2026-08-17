# The First-Principles Guide to Reverse-Engineering a Payment Routing Engine

Welcome! This guide is designed for developers who are starting their Python and programming journey. Instead of just showing you *how* code works, this guide will teach you **how to think** about the system from first principles, **how to take it apart (reverse-engineer it)**, and **why** certain design decisions were made.

By the end of this guide, you will not only understand our codebase, but you will also know how to implement this system using completely different frameworks and methodologies.

---

## 1. What is First-Principles Thinking & Reverse-Engineering?

Before diving into Python, let’s define our mental tools:

### First-Principles Thinking
This is the act of breaking a problem down to its most basic, undeniable truths and building a solution up from there. 
* *Instead of asking:* "How do other people build web APIs?"
* *You ask:* "What is a web API at its core? It is a program that listens on a port, receives text (HTTP packets), parses that text, runs logic, and sends text back. How do I solve *that*?"

### Reverse-Engineering
This is the process of analyzing a completed system to identify its components and their interrelationships. You start with the running application and strip away the layers:
1. **The API Interface** (What the user sees: HTTP requests/responses)
2. **The Orchestration Layer** (The services connecting the API to the logic)
3. **The Logic Engines** (The math: conversion, scoring, calculation)
4. **The Persistence Layer** (The database, where state is saved)

---

## 2. Core Concept 1: Asynchronous Python (`async` / `await`)

### The Code You See
In files like [payments.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/api/v1/payments.py), you see functions defined as `async def` and database calls written as `await db.execute(...)`.

### First-Principles Breakdown: The Waiter Analogy
Imagine a restaurant with one waiter (representing a single CPU core):
* **Synchronous (Blocking) Model**: The waiter takes Table 1's order, walks to the kitchen, stands there doing nothing while the chef cooks the food (waiting for database/network I/O), brings the food back to Table 1, and only *then* walks to Table 2. If the chef takes 10 minutes, Table 2 starves.
* **Asynchronous (Non-Blocking) Model**: The waiter takes Table 1's order, gives it to the kitchen, and **immediately** goes to take Table 2's order. When Table 1's food is ready, the kitchen alerts the waiter, who delivers it when he is free.

In our routing engine, fetching data from PostgreSQL or sleeping in the simulator are "cooking" operations. Using `async`/`await` allows our single waiter (the single-threaded Python process) to handle thousands of payment requests concurrently without blocking.

### First-Principles Questions to Ask Yourself
1. *Why don't we just use multiple waiters (Multi-threading)?*
   * **Truth**: In Python, the **Global Interpreter Lock (GIL)** historically prevents multiple native threads from executing Python bytecode at the same time. While threads work for I/O, `asyncio` is lighter, using less memory and avoiding complex thread-safety bugs.
2. *When is `async` a bad choice?*
   * **Truth**: If your code is calculating heavy math (CPU-bound, like rendering 3D graphics or training machine learning models), the waiter is busy doing calculation work, not waiting. `async` won't make CPU-bound tasks faster; you need **multiprocessing** (multiple physical waiters) for that.

### Alternative Ways to Implement It
* **Synchronous Flask / Django**: You could write the app using standard blocking Python. Under the hood, production servers like Gunicorn would run 4-8 separate processes (waiters) to handle concurrency.
* **Go or Node.js**: If you build this in Go, Go uses "goroutines" (ultra-lightweight threads managed by the Go runtime). In Node.js, everything is asynchronous by default using an event loop.

---

## 3. Core Concept 2: The Object-Relational Mapper (ORM)

### The Code You See
In [route.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/route.py), you see Python classes inheriting from `Base` with attributes like `Mapped[Decimal]`.

### First-Principles Breakdown: The Translation Problem
* Databases (like PostgreSQL) store data in **relations** (tables of rows and columns).
* Python stores data in **objects** (classes with attributes and methods).
* **Object-Relational Mapping (ORM)** is the bridge. It translates:
  `route.name = "Stablecoin"` in Python $\rightarrow$ `UPDATE routes SET name = 'Stablecoin' ...` in SQL.

### First-Principles Questions to Ask Yourself
1. *Do I actually need an ORM?*
   * **Truth**: No. An ORM is a convenience. You can talk to a database using raw SQL text strings.
2. *What is the cost of using an ORM?*
   * **Truth**: Performance overhead (converting database rows into Python objects takes CPU cycles) and complexity (learning SQLAlchemy's configuration rules).

### Alternative Ways to Implement It
* **Raw SQL (`asyncpg`)**: Write direct SQL strings:
  ```python
  await connection.execute("INSERT INTO transactions (amount) VALUES ($1)", amount)
  ```
  *Pros*: Blazing fast, complete control over queries.  
  *Cons*: You must manually write all SQL, handle manual validation, and prevent SQL injection.
* **Micro-ORMs (SQLModel or Peewee)**: SQLModel (built by the creator of FastAPI) combines Pydantic and SQLAlchemy, letting you write one class that acts as both a database model and an API schema.

---

## 4. Core Concept 3: The Scoring Algorithm (Comparing Apples to Oranges)

### The Code You See
In [scoring.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/scoring.py), we normalize Latency, Success Rate, and Cost to a `0.0 - 100.0` scale, multiply them by weights, and sum them.

### First-Principles Breakdown: The Normalization Problem
Suppose you have two routes:
* **Route A**: Fee = $5.00, Latency = 10 minutes, Success Rate = 98%
* **Route B**: Fee = $1.00, Latency = 120 minutes, Success Rate = 85%

Which one is better? You cannot add $5.00 + 10 \text{ minutes} + 98\%$ because their units are completely different.
* **The First Principle**: Convert every metric into a unitless score from `0` (worst) to `100` (best).
  * *Latency*: 1 min becomes 100, 120 mins becomes 0.
  * *Cost*: 0% fee becomes 100, 5% fee becomes 0.
  * *Success*: 100% success becomes 100, 0% success becomes 0.
Now that all values are unitless percentages, you can perform weighted addition!

### First-Principles Questions to Ask Yourself
1. *Why are the weights set to 40% Cost, 35% Success, and 25% Latency?*
   * **Truth**: This is a business decision. A fintech company value cost over latency. If they valued speed, they would set Latency weight to 80% and Cost to 10%.
2. *What happens to my linear formula if latency is 24 hours (1440 minutes)?*
   * **Truth**: Our current formula clamps at 120 minutes. Any latency over 120 mins gets a score of `0.0`. Without clamping, a very high latency would result in a massive negative score, distorting the math.

### Alternative Ways to Implement It
* **Non-Linear Functions (Exponential Decay)**: Instead of linear subtraction, use mathematical functions where score drops off exponentially as latency increases:
  $$Score = 100 \times e^{-k \times latency}$$
* **Constraint-Based Filtering**: Instead of scoring, use strict rules: "Find all routes with success rate > 95% and latency < 30 minutes, then pick the cheapest."

---

## 5. Core Concept 4: Background Settlement (Concurrently Simulating Time)

### The Code You See
In [settlement.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/settlement.py), we use `asyncio.create_task()` to run the settlement simulator in the background.

### First-Principles Breakdown: Response Latency vs. Background Processing
When a client hits `POST /payments`, they want an immediate answer. 
* If our simulator waited 3 seconds synchronously before responding to check if the payment settled, the API would have a 3000ms latency. This is a horrible user experience.
* **The First Principle**: Acknowledge the payment request, save it in `SETTLING` status, return a `201 Created` response instantly, and delegate the execution delay to a separate background context.

### First-Principles Questions to Ask Yourself
1. *What happens if the python app crashes or restarts while a background task is sleeping?*
   * **Truth**: In-process `asyncio` tasks live only in the application's volatile RAM. If the server crashes, the task is destroyed. The transaction in the database will be stuck in `SETTLING` status forever (an "orphan" record).
2. *How do real-world systems solve this reliability issue?*
   * **Truth**: They use persistent **Message Queues / Task Workers** (like Celery, RabbitMQ, or Redis). The API writes a message ("Process payment X") to Redis. A separate worker process reads from Redis. If the API server crashes, the worker is unaffected. If the worker crashes, Redis holds the message until it restarts.

### Alternative Ways to Implement It
* **Task Queue (Celery/Redis)**: Offload the task completely out of the FastAPI process:
  ```python
  simulate_settlement_task.delay(transaction_id)
  ```
* **Event-Driven Architecture**: Emit an event to a system like Apache Kafka. A separate microservice listens to "payment_initiated" events, processes them, and writes the results.

---

## 6. Core Concept 5: Idempotency (Preventing Double-Charging)

### The Code You See
In [payment.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/payment.py), we check if `idempotency_key` is supplied and already exists in the `transactions` table.

### First-Principles Breakdown: The Network Reliability Problem
Imagine a client sends a payment request. The server receives it, processes it, and charges the client. However, just as the server is sending the success response back, the client’s internet connection cuts out.
* The client sees a network timeout error.
* The client does not know if the payment went through.
* If the client retries the request, and the server does not have idempotency checks, the client gets **double-charged**.
* **The First Principle**: Let the client provide a unique token (Idempotency Key) representing *this specific intent*. If the server sees this key again, it does not re-run the logic; it simply returns the cached result of the original execution.

### First-Principles Questions to Ask Yourself
1. *Why do we raise a 409 Conflict if the payload changes?*
   * **Truth**: If a client sends Idempotency Key `abc` with amount `$10`, and then sends `abc` with amount `$500`, they are attempting to cheat the system or have generated a duplicate key collision. This is a severe security risk, so we abort.
2. *Where should idempotency cache be stored?*
   * **Truth**: For MVPs, the main SQL database is fine. For high-performance APIs, companies store idempotency keys in Redis with a Time-To-Live (TTL) of 24 to 48 hours, keeping the primary SQL database fast and clean.

---

## 7. How to Practice Reverse-Engineering This Codebase

Here is a step-by-step exercise you can do to test and deepen your knowledge:

### Step 1: Change the Weights
Go to [scoring.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/scoring.py) and change the weights to:
* Cost: `10%`
* Success Rate: `80%`
* Latency: `10%`
Run the tests (`python -m pytest`). See which tests fail and why. This helps you understand how the scoring math affects the system's decisions.

### Step 2: Implement a New Route Constraint
Modify `discover_routes` in [payment.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/payment.py) to exclude routes where the `success_rate` is below `95%` (0.9500), regardless of their cost or latency. 
* Write a new test in `tests/test_api.py` that asserts that a route with a success rate of 94% is ignored during payments.

### Step 3: Implement a Custom Command-Line Interface (CLI)
Try implementing a simple Python CLI script (`cli.py`) *outside* of FastAPI that:
1. Prompts you for Source Country, Destination Country, and Amount.
2. Direct-connects to the SQLAlchemy engine.
3. Discovers, scores, and prints the best route in the terminal using our service modules directly, without launching the web server.
*(This exercise proves to you that the routing logic is independent of FastAPI!)*
