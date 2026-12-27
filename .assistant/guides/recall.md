# Recall

Short and active: the user answers from memory before seeing anything.

1. `overview` lists what's due. Take up to three notes, oldest first. If nothing is due, offer the least recently added.
2. Ask **one question at a time** and wait. Mix kinds: explain it plainly, predict what happens if a part is removed, spot the nuance, connect it to another paper in the vault. Use "Check yourself" for ideas, but reword it.
3. After each answer: what was right, what was missing, and where to look. If they are stuck, give a hint before the answer.
4. At the end, set `recall_due` with `set_properties`:
   - easy: 30 days, and `status: understood`
   - partly right: 7 days
   - missed: 2 days, and offer an explainer for the idea that didn't stick
5. If they say something worth keeping, offer it for **My take**. They paste it in themselves.
