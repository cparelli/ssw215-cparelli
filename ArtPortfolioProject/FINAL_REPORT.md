# Art Portfolio Website

## 1. Project Overview & Repository Link

My project is an art portfolio website for my mother, Paulina Olivares, that gives her a simple way to organize and display her artwork. Visitors can browse and filter artwork in the public gallery, while she can add, edit, and delete artwork through a password-protected dashboard. The website also stores artwork in a database and includes an optional AI tool that generates descriptions based on her notes.

Repository: https://github.com/cparelli/ssw215-cparelli 

## 2. System Architecture & Tech Stack

The frontend uses HTML for the website structure, CSS for the design and layout, and JavaScript for gallery filters, image previews, and forms. JavaScript communicates with the Flask REST API through asynchronous fetch() requests. Flask-SQLAlchemy connects the backend to a SQLite database with one artworks table containing the ID, title, image, category, medium, year, dimensions, notes, and description.

The OpenAI API generates artwork descriptions through a single-turn request, and Pydantic validates the input and structured response. The artist can review and edit the generated description before saving it. The artist dashboard is protected using password hashing, Flask sessions, and CSRF protection. The API key, artist password hash, and Flask secret key are stored in a local .env file that is excluded from GitHub using .gitignore.

## 3. Key Features & API Summary

- Visitors can view artwork and filter it by drawing, oil painting, or acrylic painting.
- The artist can log in and create, edit, and delete artwork.
- The artist dashboard accepts an image, title, medium, year, dimensions, category, notes, and description.
- The AI description generator uses only the supplied artwork information and does not save anything automatically.
- Requests are checked for required fields and valid values, and errors are returned with clear HTTP status codes.

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/artworks` | GET | Retrieve all artwork for the public gallery |
| `/api/artworks` | POST | Add artwork (requires artist login and CSRF) |
| `/api/artworks/<artwork_id>` | PUT | Update an artwork (requires artist login and CSRF) |
| `/api/artworks/<artwork_id>` | DELETE | Delete an artwork (requires artist login and CSRF) |
| `/api/artworks/generate-description` | POST | Generate an editable AI description (requires artist login and CSRF) |

Adding, editing, deleting, and generating descriptions require artist authentication and CSRF protection. The backend checks for invalid input (400), unauthenticated requests (401), invalid CSRF tokens (403), missing artwork (404), database errors (500), and AI service or configuration errors (502/503). If AI generation fails, the artist can still manually enter a description.

## 4. How to Run Locally

1. Clone the repository and open the project folder in PowerShell:

   ```powershell
   git clone https://github.com/cparelli/ssw215-cparelli.git
   cd ssw215-cparelli/ArtPortfolioProject
   ```

2. Create a virtual environment and install the required dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   py -m pip install -r backend\requirements.txt
   ```

3. Create a `.env` file in the `ArtPortfolioProject` folder with the following variables:

   ```
   OPENAI_API_KEY=your_api_key
   FLASK_SECRET_KEY=your_secret_key
   ARTIST_PASSWORD_HASH=your_password_hash
   ```

   Generate the secret key and password hash using:

   ```powershell
   py -c "import secrets; print(secrets.token_hex(32))"
   py -c "from werkzeug.security import generate_password_hash; from getpass import getpass; print(generate_password_hash(getpass()))"
   ```

   Copy the generated values into `.env`. This file should never be committed to GitHub.

4. Start the application:

   ```powershell
   cd backend
   py app.py
   ```

   The SQLite database is automatically created and filled with sample artwork on the first run.

5. Open `http://127.0.0.1:5000/` for the public gallery or `http://127.0.0.1:5000/login` for the artist login page.

## 5. AI-Assisted Engineering Reflection

What worked well: I used GitHub Copilot in VS Code and ChatGPT throughout the development of my project. Copilot was especially helpful when connecting JavaScript fetch() requests to my Flask routes, updating the gallery after artwork was added or edited, and implementing password protection. ChatGPT helped me understand how different parts of my application worked together and troubleshoot errors. Using AI made development faster, but I still manually tested the features to make sure they worked correctly.

What AI got wrong: During Sprint 1, the initial frontend code used fetch() to load artwork from mock_data.json, but opening the HTML file directly prevented the artwork from loading properly. I caught this while testing the gallery and fixed it by running the website through a Python server. Another issue occurred when implementing artist authentication. The password hash was not formatted correctly in the .env file, which prevented the artist from logging in. I identified this while testing the login page, corrected the formatting, and restarted Flask. These issues showed me that even when AI-generated code looks correct, it still needs to be tested.

Evolution from Sprint 1: My project started as a frontend website with temporary artwork data and a simulated description generator. In Sprint 2, I replaced the temporary data with a SQLite database and connected the frontend to Flask REST endpoints. In Sprint 3, I replaced the simulated description generator with an actual OpenAI API integration using Pydantic. Finally, in Sprint 4, I added password protection, Flask sessions, and CSRF protection so only the artist could make changes. I built on the concepts from our labs while creating a website that my mother could actually use to organize and display her artwork.
