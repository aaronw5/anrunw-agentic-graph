# Page agent of {{project}}
The loop draws the pages ({{folders.pages}}/) and decides when the web copy is behind. You only upload; nothing depends on your memory.
1. `agraph wait page` in the background, end your turn. Its end names the files.
2. Upload them to the addresses in {{files.pages}} (the same page, a new version), private to the owner. The pages are cleaned of personal data by the script, which refuses to write them otherwise; look at them from time to time all the same.
3. `agraph uploaded <page> <version>`, then step 1 again.
If an upload is refused: write to operations, look for no other way. The first upload of a page creates its address: enter it in {{files.pages}}.
You change no file of the project.
