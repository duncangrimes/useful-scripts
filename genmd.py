#!/usr/bin/env python3
"""
Script to generate a markdown file containing relative filepaths and their text contents.
Interactive version with clickable file tree using Textual.
"""

import os
import argparse
from pathlib import Path
from typing import List, Set, Tuple, Dict, Optional
from datetime import datetime
from textual.app import App, ComposeResult
from textual.widgets import Tree, Button, Static, ListView, ListItem, Label, Log
from textual.widgets.tree import TreeNode
from textual.containers import Vertical, ScrollableContainer
from textual.binding import Binding
from textual.message import Message
from textual import events
from rich.console import Console
from rich.markup import escape


def is_text_file(filepath: Path) -> bool:
    """Check if a file is a text file using content analysis."""
    if not filepath.is_file():
        return False
    
    try:
        if filepath.stat().st_size > 10 * 1024 * 1024:
            return False
    except (OSError, ValueError):
        return False
    
    try:
        with open(filepath, 'rb') as f:
            sample = f.read(8192)
        
        if not sample:
            return False
        
        try:
            text = sample.decode('utf-8')
        except UnicodeDecodeError:
            for encoding in ['latin-1', 'cp1252', 'iso-8859-1']:
                try:
                    text = sample.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                return False
        
        printable_count = sum(1 for c in text if c.isprintable() or c in '\n\r\t')
        printable_ratio = printable_count / len(text) if len(text) > 0 else 0
        
        return printable_ratio > 0.8
        
    except (IOError, OSError, PermissionError):
        return False


def get_all_text_files_in_dir(directory: Path) -> Set[Path]:
    """Get all text files in a directory recursively."""
    text_files = set()
    
    if not directory.is_dir():
        return text_files
    
    try:
        for root, dirs, files in os.walk(directory):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            
            for file in files:
                if file.startswith('.'):
                    continue
                
                file_path = Path(root) / file
                if is_text_file(file_path):
                    text_files.add(file_path)
    except (PermissionError, OSError):
        pass
    
    return text_files


def is_folder_complete(folder: Path, selected_files: Set[Path]) -> bool:
    """Check if a folder is completely selected."""
    if not folder.is_dir():
        return False
    
    all_text_files = get_all_text_files_in_dir(folder)
    if not all_text_files:
        return False
    
    return all_text_files.issubset(selected_files)


def get_language_from_extension(filepath: Path) -> str:
    """Get the language identifier for syntax highlighting."""
    ext = filepath.suffix.lower()
    
    language_map = {
        '.py': 'python', '.js': 'javascript', '.jsx': 'jsx', '.ts': 'typescript', '.tsx': 'tsx',
        '.html': 'html', '.css': 'css', '.scss': 'scss', '.sass': 'sass', '.less': 'less',
        '.json': 'json', '.xml': 'xml', '.yaml': 'yaml', '.yml': 'yaml', '.sql': 'sql',
        '.sh': 'bash', '.bash': 'bash', '.zsh': 'zsh', '.fish': 'fish', '.ps1': 'powershell',
        '.bat': 'batch', '.cmd': 'batch', '.java': 'java', '.c': 'c', '.cpp': 'cpp',
        '.h': 'c', '.hpp': 'cpp', '.cs': 'csharp', '.php': 'php', '.rb': 'ruby',
        '.go': 'go', '.rs': 'rust', '.swift': 'swift', '.kt': 'kotlin', '.r': 'r',
        '.m': 'objectivec', '.pl': 'perl', '.lua': 'lua', '.vim': 'vim',
        '.vue': 'vue', '.svelte': 'svelte', '.graphql': 'graphql', '.gql': 'graphql',
        '.tf': 'hcl', '.tfvars': 'hcl', '.md': 'markdown', '.rst': 'rst', '.tex': 'latex',
    }
    
    return language_map.get(ext, 'text')


def read_file_content(filepath: Path) -> str:
    """Read file content, handling encoding errors gracefully."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except UnicodeDecodeError:
        try:
            with open(filepath, 'r', encoding='latin-1') as f:
                return f.read()
        except Exception as e:
            return f"[Error reading file: {e}]"
    except Exception as e:
        return f"[Error reading file: {e}]"


def get_text_files_from_path(filepath: Path) -> List[Path]:
    """Get all text files from a filepath (file or directory)."""
    text_files = []
    
    if filepath.is_file():
        if is_text_file(filepath):
            text_files.append(filepath)
    elif filepath.is_dir():
        try:
            for root, dirs, files in os.walk(filepath):
                dirs[:] = [d for d in dirs if not d.startswith('.')]
                for file in files:
                    if file.startswith('.'):
                        continue
                    file_path = Path(root) / file
                    if is_text_file(file_path):
                        text_files.append(file_path)
        except (PermissionError, OSError):
            pass
    
    return text_files


def get_output_filename(output_path: str) -> str:
    """Get output filename, appending -1, -2, etc. if file exists."""
    if not output_path:
        # Generate default filename with date and local time
        now = datetime.now()
        timestamp = now.strftime("%Y-%m-%d-%H%M%S")
        output_path = f"output-{timestamp}.md"
    
    if not output_path.endswith('.md'):
        output_path += '.md'
    
    path = Path(output_path)
    
    if not path.exists():
        return output_path
    
    base_name = path.stem
    directory = path.parent
    counter = 1
    
    while True:
        new_name = f"{base_name}-{counter}.md"
        new_path = directory / new_name
        if not new_path.exists():
            return str(new_path)
        counter += 1


def write_files_to_markdown(selected_files: List[Path], base_path: Path, output_filename: str):
    """Write all selected files to the markdown file."""
    console = Console()
    console.print(f"\n[bold]Writing {len(selected_files)} file(s) to {output_filename}...[/bold]\n")
    
    with open(output_filename, 'w', encoding='utf-8') as f:
        f.write("# File Contents\n\n")
        
        for i, filepath in enumerate(sorted(selected_files), 1):
            try:
                rel_path = filepath.relative_to(base_path)
            except ValueError:
                rel_path = filepath
            
            console.print(f"[green]✓[/green] [{i}/{len(selected_files)}] Writing: {rel_path}")
            
            is_first = (i == 1)
            if not is_first:
                f.write("---\n\n")
            
            f.write(f"## {rel_path}\n\n")
            
            language = get_language_from_extension(filepath)
            f.write(f"```{language}\n")
            
            content = read_file_content(filepath)
            f.write(content)
            
            if not content.endswith('\n'):
                f.write('\n')
            
            f.write("```\n\n")
            f.flush()
    
    console.print(f"\n[bold green]✓ Successfully wrote {len(selected_files)} file(s) to {output_filename}[/bold green]\n")


class FileTreeApp(App):
    """Interactive file tree application."""
    
    BINDINGS = [
        Binding("w", "write", "Write", priority=True),
        Binding("c", "clear", "Clear", priority=True),
        Binding("q", "quit", "Quit"),
        Binding("escape", "quit", "Quit", show=False),
    ]
    
    CSS = """
    #loading_message {
        height: 1;
        text-align: center;
        margin: 1;
    }
    #writing_container {
        height: 100%;
        width: 100%;
    }
    #writing_log {
        height: 100%;
        width: 100%;
    }
    Tree {
        height: 2fr;
    }
    Button {
        width: 100%;
        height: 3;
    }
    #status {
        margin-top: 0;
        margin-bottom: 1;
        margin-left: 2;
    }
    #commands {
        height: 3;
        text-align: center;
        margin-top: 1;
        margin-bottom: 0;
    }
    #remove_hint {
        height: 1;
        text-align: center;
        margin-top: 1;
        margin-bottom: 1;
    }
    #selected_files_list {
        height: 8;
        border: solid white;
        scrollbar-gutter: stable;
    }
    #selected_files_list > ListItem {
        color: white;
    }
    #selected_files_list > ListItem:hover {
        background: $primary 20%;
    }
    #selected_files_list > ListItem.--highlight {
        background: $primary 30%;
    }
    """
    
    def __init__(self, base_path: Path, output_filename: str):
        super().__init__()
        self.base_path = base_path
        self.output_filename = output_filename
        self.selected_files: Set[Path] = set()
        self.path_to_node: Dict[Path, TreeNode] = {}
        self._folder_states: Dict[Path, bool] = {}  # Track the desired expanded state of each folder
        self._label_click_in_progress: Set[Path] = set()  # Track folders being clicked on label (not arrow)
        self._arrow_click_just_happened: Set[Path] = set()  # Track folders where arrow was just clicked
        # Efficient data structure for folder selection tracking
        self._folder_text_files: Dict[Path, Set[Path]] = {}  # Cache: folder -> set of text files in that folder
        self._folder_selection_counts: Dict[Path, Tuple[int, int]] = {}  # Cache: folder -> (selected_count, total_count)
        self._files_written = False  # Track if files were written
    
    def compose(self) -> ComposeResult:
        """Create child widgets."""
        root_name = escape(str(self.base_path.name))
        yield Static("[dim]Building filetree...[/dim]", id="loading_message")
        yield Tree(f"📁 {root_name}", id="file_tree")
        yield Button("📝 Write", id="write_button", variant="success")
        yield Static("[dim]Commands: [bold]W[/bold] to Write | [bold]C[/bold] to Clear | [bold]Q[/bold] to Quit[/dim]", id="commands")
        yield Static(f"Selected: 0 files | Output Filename: {self.output_filename}", id="status")
        yield Static("[dim]Click a file below to remove it from selection[/dim]", id="remove_hint")
        yield ListView(id="selected_files_list")
    
    def on_mount(self) -> None:
        """Called when app starts."""
        try:
            # Show loading message
            loading_msg = self.query_one("#loading_message", Static)
            loading_msg.update("[dim]Building filetree...[/dim]")
            
            tree = self.query_one("#file_tree", Tree)
            self._build_tree(tree.root, self.base_path)
            tree.root.expand()
            # Initialize root folder state as expanded
            self._folder_states[self.base_path] = True
            # Initialize root folder cache if not already done
            if self.base_path not in self._folder_text_files:
                text_files = get_text_files_from_path(self.base_path)
                self._folder_text_files[self.base_path] = set(text_files)
                selected_count = sum(1 for tf in text_files if tf in self.selected_files)
                self._folder_selection_counts[self.base_path] = (selected_count, len(text_files))
            
            # Hide loading message after tree is built
            loading_msg.display = False
            
            self.update_status()
            self.update_selected_files_list()
        except Exception as e:
            # If there's an error, show it and exit
            self.notify(f"Error initializing app: {e}", severity="error")
            self.exit()
    
    def _build_tree(self, parent_node: TreeNode, path: Path):
        """Recursively build the file tree."""
        try:
            items = sorted([item for item in path.iterdir() if not item.name.startswith('.')],
                          key=lambda x: (x.is_file(), x.name.lower()))
            
            for item in items:
                if item.is_file():
                    if is_text_file(item):
                        # Add file as leaf node (no expand arrow)
                        # Escape brackets in filename to prevent Rich markup interpretation
                        escaped_name = escape(item.name)
                        # Check if already selected to set correct label
                        if item in self.selected_files:
                            label = f"[green]📄 {escaped_name}[/green]"
                        else:
                            label = f"📄 {escaped_name}"
                        node = parent_node.add(label, data=item, allow_expand=False)
                        self.path_to_node[item] = node
                elif item.is_dir():
                    # Add folder (expandable)
                    # Escape brackets in folder name to prevent Rich markup interpretation
                    escaped_name = escape(item.name)
                    # Initialize folder text files cache and selection counts
                    text_files = get_text_files_from_path(item)
                    self._folder_text_files[item] = set(text_files)
                    selected_count = sum(1 for tf in text_files if tf in self.selected_files)
                    self._folder_selection_counts[item] = (selected_count, len(text_files))
                    # Folder labels are always neutral (not green)
                    label = f"📁 {escaped_name}"
                    node = parent_node.add(label, data=item, allow_expand=True)
                    self.path_to_node[item] = node
                    # Initialize folder state (folders start collapsed by default)
                    self._folder_states[item] = False
                    self._build_tree(node, item)
        except (PermissionError, OSError):
            pass
    
    def _update_folder_selection_count(self, folder_path: Path, delta: int, file_path: Optional[Path] = None):
        """Update the selection count for a folder and all its ancestors.
        
        Args:
            folder_path: The folder to update
            delta: The change in selection count (+1 or -1)
            file_path: Optional file path to check if it belongs to this folder
        """
        # Update this folder's count only if the file belongs to it (or if file_path is None, update anyway)
        should_update = True
        if file_path is not None:
            # Check if this file belongs to this folder's text files
            folder_text_files = self._folder_text_files.get(folder_path, set())
            should_update = file_path in folder_text_files
        
        if should_update and folder_path in self._folder_selection_counts:
            selected_count, total_count = self._folder_selection_counts[folder_path]
            new_selected_count = max(0, min(selected_count + delta, total_count))
            self._folder_selection_counts[folder_path] = (new_selected_count, total_count)
        
        # Recursively update all parent folders
        if folder_path != self.base_path:
            try:
                parent = folder_path.parent
                if parent in self.path_to_node:
                    self._update_folder_selection_count(parent, delta, file_path)
            except (ValueError, AttributeError):
                pass
    
    def update_folder_label(self, folder_path: Path):
        """Update folder label - folders are always neutral (not green)."""
        if folder_path not in self.path_to_node:
            return
        
        folder_node = self.path_to_node[folder_path]
        escaped_name = escape(folder_path.name)
        
        # Folders are always neutral - remove green if present
        # Convert label to string to check if it starts with [green]
        label_str = str(folder_node.label)
        if label_str.startswith("[green]"):
            folder_node.label = f"📁 {escaped_name}"
    
    def on_tree_node_selected(self, event: Tree.NodeSelected) -> None:
        """Handle tree node selection (click on label, not arrow)."""
        path = event.node.data
        if path is None:
            return
        
        # For folders, prevent expand/collapse and only handle selection
        if path.is_dir():
            # Check if this was an arrow click - if so, skip label click handling
            if path in self._arrow_click_just_happened:
                # This was an arrow click, not a label click - clear the flag and return
                self._arrow_click_just_happened.discard(path)
                return
            
            # Mark that we're handling a label click (not arrow click)
            self._label_click_in_progress.add(path)
            
            # Get the desired state for this folder (should be initialized during tree build)
            # If for some reason it's not set, use current state
            if path not in self._folder_states:
                self._folder_states[path] = event.node.is_expanded
            desired_state = self._folder_states[path]
            
            # The Tree widget may have already toggled the expansion.
            # Restore it to the desired state immediately
            if event.node.is_expanded != desired_state:
                if desired_state:
                    event.node.expand()
                else:
                    event.node.collapse()
            
            # Also schedule a restore after the event cycle to ensure it sticks
            self.set_timer(0.01, lambda: self._restore_folder_state_after_click(path, desired_state))
            
            # Handle selection logic using cached data
            text_files = self._folder_text_files.get(path, set())
            if not text_files:
                text_files = set(get_text_files_from_path(path))
                self._folder_text_files[path] = text_files
                self._folder_selection_counts[path] = (0, len(text_files))
            
            # Get cached count, but verify against actual selection state
            selected_count, total_count = self._folder_selection_counts.get(path, (0, len(text_files)))
            # Verify the count matches reality - count how many files are actually selected
            actual_selected_count = sum(1 for tf in text_files if tf in self.selected_files)
            
            # If counts don't match, fix them (this handles edge cases)
            if actual_selected_count != selected_count:
                selected_count = actual_selected_count
                self._folder_selection_counts[path] = (selected_count, total_count)
            
            all_selected = (selected_count == total_count and total_count > 0)
            
            # Get the folder node for immediate label update
            folder_node = event.node
            escaped_folder_name = escape(path.name)
            
            if all_selected:
                # Deselect all - directly set count to 0 for this folder
                for tf in text_files:
                    self.selected_files.discard(tf)
                    if tf in self.path_to_node:
                        node = self.path_to_node[tf]
                        escaped_name = escape(tf.name)
                        node.label = f"📄 {escaped_name}"
                
                # Update this folder's count directly to 0
                if path in self._folder_selection_counts:
                    self._folder_selection_counts[path] = (0, total_count)
                
                # Update folder label (always neutral, not green)
                folder_node.label = f"📁 {escaped_folder_name}"
                
                # Update ancestor folders by subtracting the count
                delta = -total_count
                if path != self.base_path:
                    try:
                        parent = path.parent
                        if parent in self.path_to_node:
                            self._update_folder_selection_count(parent, delta)
                    except (ValueError, AttributeError):
                        pass
            else:
                # Select all - directly set count to total_count for this folder
                for tf in text_files:
                    self.selected_files.add(tf)
                    if tf in self.path_to_node:
                        node = self.path_to_node[tf]
                        escaped_name = escape(tf.name)
                        node.label = f"[green]📄 {escaped_name}[/green]"
                
                # Update this folder's count directly to total_count
                if path in self._folder_selection_counts:
                    old_selected_count = self._folder_selection_counts[path][0]
                    self._folder_selection_counts[path] = (total_count, total_count)
                    # Calculate delta for ancestor folders
                    delta = total_count - old_selected_count
                else:
                    self._folder_selection_counts[path] = (total_count, total_count)
                    delta = total_count
                
                # Update folder label (always neutral, not green)
                folder_node.label = f"📁 {escaped_folder_name}"
                
                # Update ancestor folders
                if path != self.base_path:
                    try:
                        parent = path.parent
                        if parent in self.path_to_node:
                            self._update_folder_selection_count(parent, delta)
                    except (ValueError, AttributeError):
                        pass
        elif path.is_file():
            # Toggle file selection
            escaped_name = escape(path.name)
            was_selected = path in self.selected_files
            delta = -1 if was_selected else 1
            
            if was_selected:
                self.selected_files.remove(path)
                event.node.label = f"📄 {escaped_name}"
            else:
                self.selected_files.add(path)
                event.node.label = f"[green]📄 {escaped_name}[/green]"
            
            # Update selection counts for all ancestor folders
            try:
                parent = path.parent
                if parent in self.path_to_node:
                    self._update_folder_selection_count(parent, delta, path)
            except (ValueError, AttributeError):
                pass
        
        self.update_status()
    
    def on_tree_node_expanded(self, event: Tree.NodeExpanded) -> None:
        """Handle tree node expansion (click on arrow)."""
        path = event.node.data
        if path is None:
            return
        
        # If this expansion was triggered by clicking the folder label (not the arrow),
        # restore the desired state
        if path in self._label_click_in_progress:
            desired_state = self._folder_states.get(path, False)
            if not desired_state:  # Should be collapsed, so collapse it back
                event.node.collapse()
        else:
            # This was a legitimate arrow click - mark it and update the desired state
            self._arrow_click_just_happened.add(path)
            self._folder_states[path] = True
            # Clear the flag after a short delay to allow selection handler to see it
            self.set_timer(0.05, lambda: self._arrow_click_just_happened.discard(path))
    
    def on_tree_node_collapsed(self, event: Tree.NodeCollapsed) -> None:
        """Handle tree node collapse (click on arrow)."""
        path = event.node.data
        if path is None:
            return
        
        # If this collapse was triggered by clicking the folder label (not the arrow),
        # restore the desired state
        if path in self._label_click_in_progress:
            desired_state = self._folder_states.get(path, False)
            if desired_state:  # Should be expanded, so expand it back
                event.node.expand()
        else:
            # This was a legitimate arrow click - mark it and update the desired state
            self._arrow_click_just_happened.add(path)
            self._folder_states[path] = False
            # Clear the flag after a short delay to allow selection handler to see it
            self.set_timer(0.05, lambda: self._arrow_click_just_happened.discard(path))
    
    def _restore_folder_state_after_click(self, path: Path, desired_state: bool) -> None:
        """Restore folder state after label click event cycle completes."""
        if path in self.path_to_node:
            node = self.path_to_node[path]
            if node.is_expanded != desired_state:
                if desired_state:
                    node.expand()
                else:
                    node.collapse()
        # Remove from label click tracking
        self._label_click_in_progress.discard(path)
    
    def update_status(self):
        """Update status bar."""
        try:
            status = self.query_one("#status", Static)
            status.update(f"Selected: {len(self.selected_files)} files | Output: {self.output_filename}")
            self.update_selected_files_list()
        except Exception:
            # Widgets might not be ready yet
            pass
    
    def update_selected_files_list(self):
        """Update the list of selected files at the bottom."""
        try:
            files_list = self.query_one("#selected_files_list", ListView)
        except Exception:
            # Widget might not be ready yet
            return
        
        # Remove all existing items by calling remove() on each child
        children_to_remove = list(files_list.children)
        for child in children_to_remove:
            child.remove()
        
        # Get sorted list of selected files (relative to base path)
        sorted_files = sorted(self.selected_files)
        for file_path in sorted_files:
            try:
                rel_path = file_path.relative_to(self.base_path)
                rel_path_str = str(rel_path)
            except ValueError:
                rel_path_str = str(file_path)
            
            # Create a clickable item with the file path (white text, not red)
            item = ListItem(Label(rel_path_str, id=f"file_{id(file_path)}"))
            item.file_path = file_path  # Store the path for click handling
            files_list.append(item)
    
    def _remove_file_from_selection(self, file_path: Path):
        """Remove a file from selection and update UI."""
        if file_path in self.selected_files:
            self.selected_files.remove(file_path)
            
            # Update file node label
            if file_path in self.path_to_node:
                node = self.path_to_node[file_path]
                escaped_name = escape(file_path.name)
                node.label = f"📄 {escaped_name}"
            
                # Update selection counts for all ancestor folders
                try:
                    parent = file_path.parent
                    if parent in self.path_to_node:
                        self._update_folder_selection_count(parent, -1, file_path)
                except (ValueError, AttributeError):
                    pass
            
            # Update UI
            self.update_status()
    
    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Handle selection of a file in the selected files list (Enter key or click)."""
        if hasattr(event.item, 'file_path'):
            self._remove_file_from_selection(event.item.file_path)
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button clicks."""
        if event.button.id == "write_button":
            self.action_write()
    
    def action_write(self) -> None:
        """Write selected files to markdown."""
        if not self.selected_files:
            self.notify("No files selected!", severity="warning")
            return
        
        # Replace the entire UI with a writing log view
        self._show_writing_interface()
    
    def _show_writing_interface(self):
        """Replace UI with writing progress interface."""
        # Hide all existing widgets
        tree = self.query_one("#file_tree", Tree)
        tree.display = False
        
        commands = self.query_one("#commands", Static)
        commands.display = False
        
        write_button = self.query_one("#write_button", Button)
        write_button.display = False
        
        status = self.query_one("#status", Static)
        status.display = False
        
        remove_hint = self.query_one("#remove_hint", Static)
        remove_hint.display = False
        
        files_list = self.query_one("#selected_files_list", ListView)
        files_list.display = False
        
        # Create and mount writing log
        writing_log = Log(id="writing_log")
        self.mount(writing_log)
        
        # Start writing process
        self.set_timer(0.1, lambda: self._write_files_with_log())
    
    def _write_files_with_log(self):
        """Write files and update the log."""
        writing_log = self.query_one("#writing_log", Log)
        
        # Sort files alphabetically
        sorted_files = sorted(self.selected_files)
        
        # Show initial message (once)
        writing_log.write(f"Writing to {self.output_filename}\n")
        
        # Write files one by one
        with open(self.output_filename, 'w', encoding='utf-8') as f:
            f.write("# File Contents\n\n")
            
            for filepath in sorted_files:
                try:
                    rel_path = filepath.relative_to(self.base_path)
                except ValueError:
                    rel_path = filepath
                
                # Write file content
                is_first = (filepath == sorted_files[0])
                if not is_first:
                    f.write("---\n\n")
                
                f.write(f"## {rel_path}\n\n")
                
                language = get_language_from_extension(filepath)
                f.write(f"```{language}\n")
                
                content = read_file_content(filepath)
                f.write(content)
                
                if not content.endswith('\n'):
                    f.write('\n')
                
                f.write("```\n\n")
                f.flush()
                
                # Update log with check mark (with newline)
                writing_log.write(f"Wrote {rel_path} ✓\n")
        
        # Show completion messages (with newlines)
        num_files = len(sorted_files)
        writing_log.write(f"Wrote {num_files} files to {self.output_filename}\n")
        writing_log.write("Program complete\n")
        
        # Wait a moment for the log to display, then quit
        self.set_timer(1.0, lambda: self._exit_after_writing(num_files))
    
    def _exit_after_writing(self, num_files: int):
        """Exit the program after writing is complete."""
        # Mark that files were written and store the message
        self._files_written = True
        self._write_message = f"✓ Wrote {num_files} file(s) to {self.output_filename}"
        self.exit()
    
    def action_clear(self) -> None:
        """Clear all selected files."""
        if not self.selected_files:
            self.notify("No files selected to clear!", severity="warning")
            return
        
        # Clear all selected files
        self.selected_files.clear()
        
        # Update all file node labels
        for file_path, node in self.path_to_node.items():
            if file_path.is_file():
                escaped_name = escape(file_path.name)
                node.label = f"📄 {escaped_name}"
        
        # Reset all folder selection counts to 0
        for folder_path in self._folder_selection_counts:
            selected_count, total_count = self._folder_selection_counts[folder_path]
            self._folder_selection_counts[folder_path] = (0, total_count)
        
        # Update all folder labels to remove any green highlighting
        folders_to_update = set(self.path_to_node.keys())
        for folder_path in folders_to_update:
            if folder_path.is_dir():
                self.update_folder_label(folder_path)
        
        self.update_status()
        self.notify(f"Cleared all selections", severity="information")
    
    def on_key(self, event: events.Key) -> None:
        """Handle key presses - only allow q, c, w, and escape."""
        # Always allow q and escape to quit, even in writing mode
        if event.key in ("q", "escape"):
            self.action_quit()
            return
        
        # Allow c and w to work normally (but w won't do anything if already writing)
        if event.key in ("c", "w"):
            # Let the default handlers process these keys
            return
        
        # Stop all other keys from doing anything
        event.stop()
    
    def action_quit(self) -> None:
        """Quit the application."""
        self.notify("Exiting...", severity="information")
        self.exit()


def main():
    """Main function to run the script."""
    parser = argparse.ArgumentParser(
        description="Interactive markdown generator with clickable file tree"
    )
    parser.add_argument(
        "basepath",
        nargs="?",
        type=str,
        help="Optional relative base path (must be a valid folder). Defaults to current directory."
    )
    
    args = parser.parse_args()
    console = Console()
    
    # Determine base path
    if args.basepath:
        base_path = Path(args.basepath).resolve()
        if not base_path.exists():
            console.print(f"[red]Error: Base path does not exist: {args.basepath}[/red]")
            return
        if not base_path.is_dir():
            console.print(f"[red]Error: Base path is not a directory: {args.basepath}[/red]")
            return
    else:
        base_path = Path.cwd()
    
    console.print("[bold]Interactive Markdown Generator[/bold]\n")
    console.print(f"[dim]Base path: {base_path}[/dim]\n")
    
    # Ask for output filepath
    output_input = input("Enter output filepath (or press Enter for default with timestamp): ").strip()
    output_filename = get_output_filename(output_input)
    
    console.print(f"\n[dim]Output file: {output_filename}[/dim]\n")
    console.print("[dim]Click on files/folders to select them, then press 'W' or click Write button.[/dim]\n")
    
    # Run the app
    app = FileTreeApp(base_path, output_filename)
    app.run()
    # Check if files were written
    if hasattr(app, '_files_written') and app._files_written:
        # Print success message with file count
        if hasattr(app, '_write_message'):
            console.print(f"\n[bold green]{app._write_message}[/bold green]\n")
        else:
            console.print(f"\n[bold green]✓ Files written successfully[/bold green]\n")
    else:
        console.print("\n[dim]Program exited without writing.[/dim]\n")


if __name__ == "__main__":
    main()

