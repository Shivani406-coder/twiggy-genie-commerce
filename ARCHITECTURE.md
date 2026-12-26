# Twiggy Genie Commerce - System Architecture

## 1\. Project Overview

Twiggy Genie Commerce is an AI-powered food ordering platform for restaurant discovery, menu exploration, and order management.

## 2\. Technology Stack

* Backend: Python and FastAPI
* Frontend: HTML, CSS, and JavaScript
* Database: SQLite
* AI Integration: Model Context Protocol (MCP)
* Server: Uvicorn

## 3\. System Components

* Frontend: Provides restaurant search, menu browsing, cart management, and order operations.
* Backend: FastAPI handles application requests.
* Service Layer: Manages restaurant searches, menus, carts, and orders.
* Database: SQLite stores application data.
* MCP Server: Exposes tools for AI interaction with the commerce application.

## 4\. MCP Tools

* search\_restaurants
* get\_menu
* add\_to\_cart
* view\_cart
* preview\_order
* place\_order
* track\_order
* cancel\_order

## 5\. Application Workflow

1. User searches for restaurants or food.
2. Application retrieves matching restaurants.
3. User explores menus and adds items to the cart.
4. Application generates an order preview.
5. User confirms the order.
6. Application stores and tracks the order.

## 6\. Future Enhancements

* Improved AI recommendations.
* Better natural-language understanding.
* Enhanced personalization.
* Secure payment integration.
* Improved scalability.

