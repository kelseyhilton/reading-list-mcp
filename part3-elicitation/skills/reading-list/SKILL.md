---
name: reading-list
description: How to manage the user's reading list with the reading-list tools. Use whenever the user wants to add, find, or remove books.
---

# Managing the reading list

- Before adding a book, call `search_books` with the title. If it's already there, tell the user instead of adding a duplicate.
- Write titles in title case and authors as "First Last".
- When the user mentions why they want to read something, save it in `notes`.
- Only call `delete_book` with an id you got from `search_books` in this conversation.
