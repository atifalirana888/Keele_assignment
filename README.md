Generative AI acknowledgement: parts of this code were created with assistance from OpenAI ChatGPT and were reviewed and understood by the author, as declared in the submission.
# PennyPilot

A private, offline personal finance tracker. PennyPilot lets you record income and expenses, set monthly category budgets, search and filter your history, and export your records to CSV.

The project ships in **two interfaces that share the same data and the same finance service**:

| Version | File | Description |
|---|---|---|
| Terminal (text-based) | `cli.py` | Menu-driven command-line app |
| Desktop GUI | `gui.py` | Tkinter desktop app with dashboard, tables and dialogs |

Because both versions use the same service layer, anything you add in one appears in the other.

---

## Features

- Add, edit and delete income and expense transactions
- Categories for both income and expenses
- Monthly dashboard: total income, spending, net balance and spending by category
- Monthly budgets per expense category, with on-track / over-budget status
- Search, filter (month, type, category) and sort transactions
- Export the currently filtered transactions to CSV
- Data saved automatically to a local file, with no account and no internet needed
- Input validation for dates, months, amounts and categories

### GUI extras
- Overview page with metric cards and progress bars
- Transactions table with live search
- Budgets page with edit and remove controls
- Keyboard shortcuts: `Ctrl+N` add transaction, `Ctrl+F` find transactions

---

## Requirements

- Python 3.10 or newer *(adjust to the version you tested)*
- No third-party packages. Only the standard library is used (`tkinter` for the GUI)

`tkinter` is included with the standard Python installer on Windows and macOS. On some Linux distributions, you may need to install it, for example, `sudo apt install python3-tk`.

---

## Getting started

Clone the repository and move into it:

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
```

### Run the terminal version

```bash
python cli.py
```

Try it with sample data:

```bash
python cli.py --demo
```

Menu options:

```
1  Monthly dashboard       6  View monthly budgets
2  Search / sort entries   7  Set or update budget
3  Add transaction         8  Remove budget
4  Edit transaction        9  Export filtered CSV
5  Delete transaction      0  Exit
```

### Run the GUI version

```bash
python gui.py

## Project structure

```
.
├── cli.py              # Terminal interface
├── gui.py              # Tkinter desktop interface
├── pennypilot/
│   ├── bootstrap.py    # Command-line data options and service setup
│   ├── models.py       # Categories, validation and money formatting
│   ├── service.py      # Shared finance logic (summaries, filtering, budgets, export)
│   └── storage.py      # Reading and writing the local data file
|   └── int.py
├── Assets/
│   ├── budgets_preview.png # Screenshot of budget page
│   ├── Overview_preview.png # Screenshot of overview page
│   ├── transaction_preview.png # Screenshot of transaction page
├── .Vscode/
│   ├── launch.jason
```

---

## How it works

Both interfaces call the same `FinanceService` in `pennypilot/service.py`. The interfaces only handle input and display. Validation, calculations and saving happen in the shared layer. This keeps the two versions consistent and avoids duplicated logic.

---

## Git workflow

This repository was built with small, regular commits and feature branches merged through pull requests:

- The terminal version and the GUI version were each developed on their own branch
- Each change was committed separately with a clear message
- Each branch was merged into `main` through its own pull request

---

## Screenshots

*(Add images here after uploading them to the repo, for example in a `screenshots/` folder.)*

```markdown
![Overview](https://kommodo.ai/i/CevWQZDTUsJBMRLLGTZq)
![Add transaction](https://kommodo.ai/i/ttMy65pZaLlT5lU4QSye)
![Add budget](https://kommodo.ai/i/jXxxKbXDertRW1G4Tlmo)
```

---

## Academic note

This project was created as coursework for the Foundation of Programming subject at Keele University.


---

## Author

**Atif**
MSc AI & Data Science, Keele University
