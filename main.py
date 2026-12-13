import os
# --- MUST BE AT THE VERY TOP ---
os.environ['KIVY_WINDOW'] = 'sdl2'
os.environ['KIVY_GL_BACKEND'] = 'sdl2'
os.environ['KIVY_NO_ARGS'] = '1'
# -------------------------------

import threading
import time
import base64
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.popup import Popup
from kivy.uix.behaviors import ButtonBehavior
from kivy.graphics import Color, Rectangle
from kivy.clock import Clock
import requests

# Android Permission Request
try:
    from android.permissions import request_permissions, Permission
    request_permissions([Permission.READ_EXTERNAL_STORAGE, Permission.WRITE_EXTERNAL_STORAGE])
except Exception:
    pass

FIREBASE_URL = "https://blaque-chart-default-rtdb.firebaseio.com/"


class FileItem(ButtonBehavior, BoxLayout):
    def __init__(self, filepath, text, is_dir, img_source, callback, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.size_hint_y = None
        self.height = 140
        self.filepath = filepath
        self.callback = callback
        self.padding = 5

        icon_box = BoxLayout(size_hint=(1, 0.75))
        
        if img_source:
            try:
                img = KivyImage(source=img_source, allow_stretch=True, keep_ratio=True)
                icon_box.add_widget(img)
            except Exception:
                self._add_fallback_icon(icon_box, "IMG", (0.2, 0.6, 1, 1))
        else:
            if is_dir:
                self._add_fallback_icon(icon_box, "FOLDER", (1, 0.8, 0.2, 1))
            elif text.startswith("VIDEO") or "🎬" in text:
                self._add_fallback_icon(icon_box, "VIDEO", (0.8, 0.2, 0.8, 1))
            elif text.startswith("MUSIC") or "🎵" in text:
                self._add_fallback_icon(icon_box, "MUSIC", (0.2, 0.8, 0.4, 1))
            else:
                self._add_fallback_icon(icon_box, "FILE", (0.6, 0.6, 0.6, 1))
                
        self.add_widget(icon_box)

        lbl = Label(text=text, size_hint=(1, 0.25), font_size='11sp', halign='center', valign='middle', shorten=True, shorten_from='right')
        lbl.bind(size=lbl.setter('text_size'))
        self.add_widget(lbl)

    def _add_fallback_icon(self, parent_box, label_text, color):
        box = BoxLayout(size_hint=(1, 1))
        with box.canvas.before:
            Color(*color)
            rect = Rectangle(pos=box.pos, size=box.size)
        box.bind(pos=lambda w, p: setattr(rect, 'pos', p), size=lambda w, s: setattr(rect, 'size', s))
        
        lbl = Label(text=label_text, font_size='14sp', bold=True, color=(1, 1, 1, 1))
        box.add_widget(lbl)
        parent_box.add_widget(box)

    def on_release(self):
        self.callback(self)


class InternetChatApp(App):
    def build(self):
        self.title = "P2P Chat & Files"
        self.my_id = ""
        self.target_id = ""
        self.selected_file_path = None
        self.last_msg_time = 0
        self.running = True
        self.current_path = '/storage/emulated/0/'

        layout = BoxLayout(orientation='vertical', padding=10, spacing=5)

        # LOGIN
        login_layout = BoxLayout(size_hint=(1, 0.12), spacing=5)
        self.my_id_input = TextInput(hint_text="Your ID", multiline=False, size_hint=(0.4, 1))
        self.target_id_input = TextInput(hint_text="Target ID", multiline=False, size_hint=(0.4, 1))
        self.login_btn = Button(text="Connect", size_hint=(0.2, 1), background_color=(0.2, 0.6, 0.8, 1))
        self.login_btn.bind(on_press=self.start_chat)
        login_layout.add_widget(self.my_id_input)
        login_layout.add_widget(self.target_id_input)
        login_layout.add_widget(self.login_btn)
        layout.add_widget(login_layout)

        # CHAT LOG
        self.scroll = ScrollView(size_hint=(1, 0.55))
        self.chat_log = Label(text="Enter IDs and tap Connect.\n", 
                              size_hint_y=None, halign='left', valign='top', text_size=(380, None))
        self.chat_log.bind(texture_size=self.chat_log.setter('size'))
        self.scroll.add_widget(self.chat_log)
        layout.add_widget(self.scroll)

        # FILE STATUS
        self.file_status = Label(text="No file selected", size_hint=(1, 0.05), color=(1, 0.6, 0.2, 1))
        layout.add_widget(self.file_status)
        
        self.preview = KivyImage(size_hint=(1, 0.1))
        layout.add_widget(self.preview)

        # INPUT - using plain text buttons (no emoji)
        input_layout = BoxLayout(size_hint=(1, 0.18), spacing=5)
        self.msg_input = TextInput(hint_text="Type a message...", multiline=False, size_hint=(0.55, 1))
        input_layout.add_widget(self.msg_input)
        
        self.file_btn = Button(text="Pick File", size_hint=(0.15, 1), background_color=(0.8, 0.6, 0.2, 1))
        self.file_btn.bind(on_press=self.show_file_picker)
        input_layout.add_widget(self.file_btn)

        self.clear_btn = Button(text="Clear", size_hint=(0.1, 1), background_color=(0.8, 0.2, 0.2, 1))
        self.clear_btn.bind(on_press=self.clear_file)
        input_layout.add_widget(self.clear_btn)

        self.send_btn = Button(text="Send", size_hint=(0.2, 1), background_color=(0.2, 0.8, 0.4, 1))
        self.send_btn.bind(on_press=self.on_send_clicked)
        input_layout.add_widget(self.send_btn)
        layout.add_widget(input_layout)

        return layout

    def update_chat(self, message):
        Clock.schedule_once(lambda dt: self._add_to_log(message), 0)

    def _add_to_log(self, message):
        self.chat_log.text += f"\n{message}"
        self.scroll.scroll_y = 0

    def start_chat(self, instance):
        self.my_id = self.my_id_input.text.strip()
        self.target_id = self.target_id_input.text.strip()
        if not self.my_id or not self.target_id:
            self.update_chat("Please enter both IDs.")
            return
        self.update_chat(f"Connected as '{self.my_id}'. Chatting with '{self.target_id}'.")
        self.login_btn.disabled = True
        threading.Thread(target=self.poll_messages, daemon=True).start()

    def poll_messages(self):
        while self.running:
            try:
                url = f"{FIREBASE_URL}messages.json?orderBy=\"timestamp\"&limitToLast=10"
                response = requests.get(url, timeout=10)
                data = response.json()
                if data:
                    for key, msg in data.items():
                        if msg.get('to') == self.my_id and msg.get('timestamp', 0) > self.last_msg_time:
                            self.last_msg_time = msg['timestamp']
                            if msg.get('type') == 'text':
                                self.update_chat(f"Them: {msg['content']}")
                            elif msg.get('type') == 'file':
                                self.receive_file(msg['filename'], msg['content'])
                            requests.delete(f"{FIREBASE_URL}messages/{key}.json")
            except Exception as e:
                print(f"Polling error: {e}")
            time.sleep(2)

    def on_send_clicked(self, instance):
        if self.selected_file_path:
            threading.Thread(target=self.send_file, args=(self.selected_file_path,), daemon=True).start()
        else:
            self.send_message()

    def send_message(self):
        if not self.my_id or not self.target_id:
            self.update_chat("Please connect first.")
            return
        msg = self.msg_input.text.strip()
        if not msg: return
        try:
            payload = {"from": self.my_id, "to": self.target_id, "type": "text", "content": msg, "timestamp": int(time.time() * 1000)}
            requests.post(f"{FIREBASE_URL}messages.json", json=payload, timeout=10)
            self.update_chat(f"You: {msg}")
            self.msg_input.text = ""
        except Exception as e:
            self.update_chat(f"Failed to send: {e}")

    def send_file(self, file_path):
        filename = os.path.basename(file_path)
        self.update_chat(f"Uploading {filename}...")
        try:
            with open(file_path, 'rb') as f:
                file_data = f.read()
            base64_data = base64.b64encode(file_data).decode('utf-8')
            payload = {"from": self.my_id, "to": self.target_id, "type": "file", "filename": filename, "content": base64_data, "timestamp": int(time.time() * 1000)}
            requests.post(f"{FIREBASE_URL}messages.json", json=payload, timeout=30)
            self.update_chat(f"Sent file: {filename}")
            self.clear_file(None)
        except Exception as e:
            self.update_chat(f"Upload failed: {e}")

    def receive_file(self, filename, base64_data):
        self.update_chat(f"Receiving {filename}...")
        try:
            file_bytes = base64.b64decode(base64_data)
            save_path = f'/storage/emulated/0/Download/{filename}'
            with open(save_path, 'wb') as f:
                f.write(file_bytes)
            self.update_chat(f"Received: {filename}\nSaved to Download.")
            ext = filename.lower().split('.')[-1]
            if ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp']:
                def update_preview(dt):
                    self.preview.source = save_path
                    self.preview.reload()
                Clock.schedule_once(update_preview, 0)
        except Exception as e:
            self.update_chat(f"Failed to save file: {e}")

    def show_file_picker(self, instance):
        try:
            content = BoxLayout(orientation='vertical', spacing=5)
            
            path_lbl = Label(text=self.current_path, size_hint_y=0.08, font_size='12sp')
            content.add_widget(path_lbl)

            top_bar = BoxLayout(size_hint_y=0.1, spacing=5)
            up_btn = Button(text="Up", size_hint_x=0.3)
            dl_btn = Button(text="Download", size_hint_x=0.35)
            pic_btn = Button(text="Pictures", size_hint_x=0.35)
            top_bar.add_widget(up_btn)
            top_bar.add_widget(dl_btn)
            top_bar.add_widget(pic_btn)
            content.add_widget(top_bar)

            scroll = ScrollView(size_hint_y=0.7)
            grid = GridLayout(cols=3, spacing=5, size_hint_y=None)
            grid.bind(minimum_height=grid.setter('height'))
            scroll.add_widget(grid)
            content.add_widget(scroll)

            btn_layout = BoxLayout(size_hint_y=0.12, spacing=10)
            cancel_btn = Button(text="Cancel", background_color=(0.8, 0.2, 0.2, 1))
            btn_layout.add_widget(cancel_btn)
            content.add_widget(btn_layout)

            popup = Popup(title="Pick a File", content=content, size_hint=(0.95, 0.95))

            def load_dir(path):
                self.current_path = path
                path_lbl.text = path
                grid.clear_widgets()
                
                try:
                    if path != '/storage/emulated/0/':
                        parent = os.path.dirname(path.rstrip('/'))
                        item = FileItem(filepath=parent, text="Parent", is_dir=True, img_source='', callback=item_pressed)
                        grid.add_widget(item)
                    
                    files = sorted(os.listdir(path))
                    for f in files:
                        full_path = os.path.join(path, f)
                        is_dir = os.path.isdir(full_path)
                        
                        img_src = ''
                        if is_dir:
                            display_name = f
                        else:
                            ext = f.lower().split('.')[-1]
                            if ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp']:
                                img_src = full_path
                                display_name = f
                            elif ext in ['mp4', 'mkv', 'avi', 'mov', '3gp']:
                                display_name = "VIDEO: " + f
                            elif ext in ['mp3', 'wav', 'ogg', 'm4a', 'aac']:
                                display_name = "MUSIC: " + f
                            else:
                                display_name = f

                        item = FileItem(filepath=full_path, text=display_name, is_dir=is_dir, img_source=img_src, callback=item_pressed)
                        grid.add_widget(item)
                except Exception as e:
                    self.update_chat(f"Error reading dir: {e}")

            def item_pressed(item):
                if item.is_dir:
                    load_dir(item.filepath)
                else:
                    self.selected_file_path = item.filepath
                    filename = os.path.basename(item.filepath)
                    self.file_status.text = f"Ready: {filename}"
                    self.update_chat(f"Selected: {filename}")
                    
                    ext = filename.lower().split('.')[-1]
                    if ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp']:
                        self.preview.source = item.filepath
                        self.preview.reload()
                    else:
                        self.preview.source = ""
                    popup.dismiss()

            up_btn.bind(on_press=lambda x: load_dir(os.path.dirname(self.current_path.rstrip('/'))))
            dl_btn.bind(on_press=lambda x: load_dir('/storage/emulated/0/Download/'))
            pic_btn.bind(on_press=lambda x: load_dir('/storage/emulated/0/Pictures/'))
            cancel_btn.bind(on_press=popup.dismiss)

            load_dir(self.current_path)
            popup.open()
            
        except Exception as e:
            self.update_chat(f"File picker error: {e}")
            print(f"File picker error: {e}")

    def clear_file(self, instance):
        self.selected_file_path = None
        self.file_status.text = "No file selected"
        self.preview.source = ""

if __name__ == '__main__':
    InternetChatApp().run()