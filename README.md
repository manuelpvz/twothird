# Guess ⅔ of the Average: classroom experiment

A Streamlit app for running the ⅔ guessing game in class. Students submit their major, class level and a number from 0 to 100. The instructor board opens and closes rounds and shows a live response count. When you reveal a round, it shows the average, the target, the winner, a histogram with level-k marks, and breakdowns by reasoning depth, class level and major.

- **Student link:** `https://your-app-name.streamlit.app`
- **Instructor board:** `https://your-app-name.streamlit.app/?mode=instructor`

## Deploy (about 10 minutes)

1. **Create a GitHub repository.** On github.com, click New repository and name it, for example `two-thirds-game`. It can be public or private. Upload `app.py`, `requirements.txt`, `.gitignore` and the `.streamlit` folder with `config.toml` in it. Don't upload a real `secrets.toml`.
2. **Deploy on Streamlit Community Cloud.** Go to share.streamlit.io, sign in with GitHub, click Create app, pick the repository, and set the main file to `app.py`. Choose a custom subdomain if you like, for example `eco-two-thirds`.
3. **Add Secrets.** Before deploying, or later under App settings > Secrets, paste:
   ```
   INSTRUCTOR_PASSWORD = "your-password"
   APP_URL = "https://eco-two-thirds.streamlit.app"
   ```
   `APP_URL` is only used to draw the QR code on the board.
4. Open the instructor link, sign in, and run a test round in the **Practice session**.

## Running a class

1. **Before class:** open the app once. Community Cloud puts idle apps to sleep, and waking one takes a minute.
2. Choose the class session (Public Economics & Ethics, or Environmental & Resource Economics) and click **Open submissions**. Students scan the QR code or use the link.
3. When the count stops rising, click **Reveal results**. This also closes submissions. Students' screens update with the target, the winning ticket, and how far their own guess was.
4. **Round 2:** click **+**, then **Open submissions** again.
5. **After class:** Data tools > **Download all responses (CSV)**.

## Things to know

- **Storage is temporary.** Responses live in a SQLite file on the Streamlit server. They survive while the app is running, but a restart, a redeploy or a long sleep wipes them. Download the CSV after each class. You can import it again later from Data tools > Restore.
- **No logins.** Each browser gets a ticket code, kept in the page address. A student who refreshes keeps the same ticket. A student who opens the link in a second browser could submit twice; the ticket codes show this in the CSV.
- **Preview:** the sidebar's **Preview with sample data** toggle shows the board with made-up responses without saving anything.
- **Run locally:** `pip install -r requirements.txt`, create `.streamlit/secrets.toml` from the example, then `streamlit run app.py`.
