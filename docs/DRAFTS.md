# The page of a draft
Each paper with a draft gets a page: the LaTeX source on the left, the PDF on the right, joined line by line. You can change the source there and save it into the paper, and you can keep the paper the same as an Overleaf project.

The examples use paper P1 of the bread project, with `draft = "p1/main.pdf"` in its `[[paper]]` block. `p1/` is the folder of the paper and `p1/main.tex` its main file.

## What you need
- A LaTeX program: tectonic, or else latexmk. `latex.command` names another one.
- poppler (`pdfinfo`, `pdftotext`, `pdftoppm`).
- To compile: `sandbox-exec` on macOS or `bwrap` on Linux, see "The compile".
- A browser that can reach the internet: the editor is loaded from a public server.

Without a LaTeX program the page shows the PDF of the folder, the two sides are joined by the headings only, and nothing can be edited. Without poppler there are no pictures of the pages. Without the `.tex` file there is no source. `./agraph check` says what is missing.

## What the page shows
The page is `pages/draft-p1/index.html`. The loop draws it, and `./agraph draft P1` draws it at once.

- The source, with a list of sections and files and a search in all files.
- The pages of the PDF. A click in the PDF leads to the line of the source. A click on a line number, or "Show in PDF", leads the other way.
- "Source notes" shows or hides the comments that stay here (`latex.notes`, by default those that start with `% src:`).
- The date of the PDF, the number of open references (??), and why a newer version is not shown.

A new PDF is made when the sources have been left alone for `draft.quiet_minutes` (10 minutes), and at once after `agraph` has written a change into the paper. It is compiled in a copy. If `main.pdf` in the folder of the paper is missing or older, the page replaces it (`latex.write_pdf`). If the source does not compile, the page keeps the last PDF and shows the message of the compiler.

Earlier drafts named in `earlier = ["p1/draft1/main.pdf"]` are on the same page. Only the newest draft can be edited.

## Editing
```
./agraph serve
```
It prints the addresses of the pages. It listens on this machine only (127.0.0.1, port 8765, or `--port N`) and ends with Ctrl-C. The loop must be running (`./agraph start`) and not paused. Opened as a file, the page can only be read.

Change the text and press Save. What you have typed and not saved is kept in the browser. After Save the loop takes the change:

1. It merges the change with the files as they are now.
2. It compiles the result in a confined copy.
3. It writes the changed files into the folder of the paper. The files as they were are kept in `queue/draft/p1/before/`. The queue folder is not in git, so these copies are not in the backup.
4. If the paper is joined with Overleaf, the change goes there too.

The page says what became of the change:

| On the page | Meaning |
|---|---|
| Saved, not in the paper yet | It waits for the loop. If the files of the paper do not compile at the moment, it says so and is tried again. |
| Not in the paper: it does not compile or may not go out | Nothing was changed. The reason is shown: the message of the compiler, or personal data. Your text is kept: correct it and save again. |
| Not in the paper: the same lines were changed there meanwhile | Nothing was overwritten. The page shows what the paper has now. Correct your text and save again, or choose "Use my lines" or "Discard my change". |
| In the paper since ... | Done. If it is not on Overleaf yet, the reason follows. |

"Take back" withdraws a saved change that is not in the paper yet. Press it, then "Remove it for good". On a web copy the change may have been read already; then it goes out of the paper again when saved changes are next read.

The page warns before you edit a file that a script writes (`draft.scripts`).

## The compile
A compile never runs in the folder of the paper, and it runs without shell escape. With `latex.confine = true` it can read neither the home folder nor the project, except its copy, the caches of tectonic, your font folders and the folders in `latex.reads`. This uses `sandbox-exec` on macOS and `bwrap` on Linux. It matters because a change from a page or from Overleaf is text of somebody else.

If neither program is there, nothing is compiled and nothing can be edited. `latex.confine = false` compiles without this protection.

## Personal data
The page is made without your user name, the name of your home folder, local paths, e-mail addresses, passwords and keys, and the words of `private.words` (words of at least 3 characters; `private.words_file` names a file outside the project with more).

- In a comment, names, paths and addresses are taken out on the page. In the paper they stay.
- Anywhere else in a file, the file is not shown and cannot be edited (alert PRIVATE). A PDF that contains them is not shown.
- A saved change that adds them is not taken over.

What may stand in a paper all the same, such as the address of an author, goes into `private.allowed`.

## Overleaf
This uses Overleaf's "git integration", which is a paid feature.

**1. Enter the address** in `agraph.toml`, without any login in it:
```
[[paper]]
key = "P1"
...
overleaf = "https://git.overleaf.com/<project id>"
```

**2. Let git keep the login.** On macOS:
```
git config --global credential.helper osxkeychain
```
On Linux use for example `libsecret` or `cache`. `cache` forgets the login after a while, and then the rounds fail.

**3. Join.** You do this yourself, not an agent, in a terminal of your own:
```
./agraph overleaf join P1
```
git asks once for the user name (`git`) and the token, and the credential helper keeps them. Never put a token into a file, an address, a chat or a command line. `agraph` never sees it.

`join` sends the paper into an empty project, one that holds only Overleaf's own template. If the project already has a paper, the files that both sides have must be the same, otherwise nothing is changed. If the folder of the paper is empty, the paper is taken from Overleaf. Before it sends anything, the paper must compile.

`./agraph overleaf dry P1` says what a command would do and changes neither side. Before the paper is joined it asks for the login too, so run it yourself.

**After that** the loop does a round every `overleaf.every_minutes` (10 minutes), and after each change saved on the page. `./agraph overleaf sync P1` does one at once. A round fetches, merges, compiles, takes over what changed there and sends what changed here. It never forces a push. The page then renews `main.pdf`.

**What goes there:** only what a compile needs (more files: `latex.more`). Comments that start with `% src:` stay here and return to their lines after a change on Overleaf. All other comments go both ways. Nothing is sent that contains personal data, or that does not compile by itself. With `overleaf.send = false` changes come here and nothing goes there.

**What is not taken from Overleaf:** files and folders whose names start with a dot, and every kind of file that a paper does not need, such as `.md`, `.sh` or `latexmkrc`. Text, pictures, style files, data tables and fonts are taken. A change made there that does not compile is not taken over.

**If the token stops working,** there is an alert. Run `git --git-dir queue/overleaf/p1/clone fetch` in a terminal of your own, and git asks again (not tried).

### Conflict
A conflict means that the same place was changed here and on Overleaf. Nothing is changed on either side, and there is an alert.

1. Open the files in `queue/overleaf/p1/conflict/`. They hold both versions between marks (`<<<<<<<`, `=======`, `>>>>>>>`).
2. Put them right and take the marks away.
3. Run `./agraph overleaf resolved P1`.

A round never writes over a file there that you have worked on. What changes on either side meanwhile is merged in. If that fails, `resolved` says so and the file contains marks again.

For a picture, `conflict/` holds the one of Overleaf and `conflict.here/` the one from here. Put the one you want into `conflict/`.

If a file was removed on Overleaf and the paper here still reads it, the alert says so and `conflict/` has nothing for it. Stop reading it here, or put it back on Overleaf.

## A copy of the page on the web
A page agent can upload the page like the others (`./agraph role page`). To save changes on that copy, set `draft.web_edits_minutes`, and the page needs a database. `./agraph wait page` then tells the agent how often to read it: the collection `edit`, followed by
```
./agraph edits in P1 <file with the answer, or none>
```
This part has been written and never run.

## Settings
| Setting | Default | Meaning |
|---|---|---|
| `latex.command` | `""` | makes the PDF; `""` = tectonic, otherwise `latexmk -pdf` |
| `latex.network` | `true` | tectonic may fetch packages that are not here yet |
| `latex.confine` | `true` | compile without access to the home folder and the project |
| `latex.reads` | `[]` | more folders that a compile needs |
| `latex.seconds` | `120` | then a compile is stopped |
| `latex.write_pdf` | `true` | replace a missing or older PDF in the folder of the paper |
| `latex.more` | `[]` | files a compile needs and `agraph` does not find, e.g. `"data/*.csv"` |
| `latex.leave_out` | `["__pycache__", "archive"]` | folders that a compile does not read |
| `latex.notes` | `'^%+ *src:'` | comments that stay here; `""` = none |
| `latex.top`, `latex.bottom` | `0.075`, `0.93` | what stands above or below these shares of a page is not joined with the source |
| `draft.quiet_minutes` | `10` | wait this long after the last change of the sources |
| `draft.dpi` | `150` | sharpness of the pictures of the pages |
| `draft.scripts` | `[]` | beginnings of paths of files that scripts write, e.g. `"tables/"` |
| `draft.web_edits_minutes` | `0` | how often saved changes on the web copy are read; `0` = not read |
| `overleaf.send` | `true` | `false`: nothing goes to Overleaf |
| `overleaf.every_minutes` | `10` | time between two rounds |
| `overleaf.author` | `"agraph <agraph@example.org>"` | name and address in the history on Overleaf |
| `overleaf.message` | `"Changes from the project folder"` | message of each commit there |
| `private.words` | `[]` | more words to take out of web pages |
| `private.allowed` | `[]` | what may stand in a paper all the same |
| `private.words_file` | `""` | the same as `private.words`, one word a line |

## Tried and not tried
**Tried:**
- in tests, with a local bare repository in the place of Overleaf
- with real tectonic
- by hand in Chrome on macOS, with the bread example

**Not tried** with this code:
- a real Overleaf project
- Linux and `bwrap`
- latexmk and TeX Live
- saving on a web copy (claude.ai)
