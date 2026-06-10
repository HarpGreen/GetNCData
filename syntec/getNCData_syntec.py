"""
机床坐标读取工具 - Modbus TCP 客户端
配置文件: modbus_reader.ini
"""

import tkinter as tk
from tkinter import ttk, messagebox
import socket
import struct
import threading
import configparser
import os


class ModbusReaderGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("新代机床数据读取")
        self.root.geometry("300x80")
        self.root.resizable(False, False)
        
        self.root.iconbitmap('res/connect.ico')

        self.config_file = "config.ini"
        
        self.load_config()
        self.create_widgets()
        
    def create_widgets(self):
        # 按钮行 - 靠左
        button_frame = ttk.Frame(self.root)
        button_frame.pack(pady=(10,5), anchor=tk.W, padx=10)
        
        self.fetch_btn = ttk.Button(button_frame, text="读取", command=self.fetch_values)
        self.fetch_btn.pack(side=tk.LEFT, padx=(0,5))
        
        self.copy_btn = ttk.Button(button_frame, text="复制输出", command=self.copy_result)
        self.copy_btn.pack(side=tk.LEFT)
        
        # 输出框
        self.result_var = tk.StringVar()
        self.result_entry = ttk.Entry(self.root, textvariable=self.result_var, font=('Consolas', 10), state='readonly')
        self.result_entry.pack(padx=10, pady=5, fill=tk.X)
        
        # 绑定复制快捷键
        self.result_entry.bind('<Control-c>', lambda e: self.copy_result())
        self.root.bind('<Control-c>', lambda e: self.copy_result())
        
    def load_config(self):
        if not os.path.exists(self.config_file):
            messagebox.showerror("错误", f"配置文件 {self.config_file} 不存在")
            self.root.quit()
            return
        
        try:
            config = configparser.ConfigParser()
            config.read(self.config_file, encoding='utf-8')
            
            if 'modbus' not in config:
                messagebox.showerror("错误", "配置文件缺少 [modbus] 节")
                self.root.quit()
                return
            
            self.host = config.get('modbus', 'host')
            self.port = config.getint('modbus', 'port')
            self.slave_id = config.getint('modbus', 'slave_id')
            
            addr_str = config.get('modbus', 'addresses')
            self.addresses = [int(x.strip()) for x in addr_str.split(',') if x.strip()]
            
            scale_str = config.get('modbus', 'scales', fallback='')
            if scale_str:
                self.scales = [float(x.strip()) for x in scale_str.split(',') if x.strip()]
            else:
                self.scales = [1.0] * len(self.addresses)
            
            while len(self.scales) < len(self.addresses):
                self.scales.append(1.0)
            self.scales = self.scales[:len(self.addresses)]
            
        except Exception as e:
            messagebox.showerror("错误", f"配置文件解析失败: {e}")
            self.root.quit()
    
    def newda_reg_to_modbus_start(self, newda_reg):
        return newda_reg * 2
    
    def build_modbus_read_request(self, slave_id, start_addr, count):
        return struct.pack('>HHHBBHH', 0x0000, 0x0000, 0x0006, slave_id, 0x03, start_addr, count)
    
    def parse_modbus_response(self, response, expected_count):
        if len(response) < 9:
            return None, "响应长度不足"
        if response[7] & 0x80:
            return None, f"Modbus错误码: {response[8]}"
        if response[7] != 0x03:
            return None, f"功能码错误"
        if response[8] != expected_count * 2:
            return None, "数据长度不符"
        values = []
        for i in range(expected_count):
            values.append((response[9 + i*2] << 8) | response[9 + i*2 + 1])
        return values, None
    
    def combine_32bit_value(self, high_reg, low_reg):
        combined = (high_reg << 16) | low_reg
        if combined >= 0x80000000:
            combined = combined - 0x100000000
        return combined
    
    def fetch_values(self):
        self.fetch_btn.config(state=tk.DISABLED)
        self.result_var.set("读取中...")
        threading.Thread(target=self._fetch_worker, daemon=True).start()
    
    def _fetch_worker(self):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(3.0)
            sock.connect((self.host, self.port))
            
            output = []
            for i, addr in enumerate(self.addresses):
                modbus_start = self.newda_reg_to_modbus_start(addr)
                sock.sendall(self.build_modbus_read_request(self.slave_id, modbus_start, 2))
                response = sock.recv(256)
                raw, err = self.parse_modbus_response(response, 2)
                
                if err:
                    output.append("ERROR")
                else:
                    val = self.combine_32bit_value(raw[0], raw[1]) * self.scales[i]
                    output.append(f"{val:.6f}".rstrip('0').rstrip('.'))
            
            sock.close()
            self.root.after(0, self._show_result, ", ".join(output))
            
        except socket.timeout:
            self.root.after(0, self._show_error, "连接超时")
        except ConnectionRefusedError:
            self.root.after(0, self._show_error, "连接被拒绝")
        except Exception as e:
            self.root.after(0, self._show_error, str(e))
    
    def _show_result(self, result):
        self.result_var.set(result)
        self.fetch_btn.config(state=tk.NORMAL)
    
    def _show_error(self, error_msg):
        self.result_var.set(f"错误: {error_msg}")
        self.fetch_btn.config(state=tk.NORMAL)
        messagebox.showerror("错误", error_msg)
    
    def copy_result(self):
        text = self.result_var.get()
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

def main():
    root = tk.Tk()
    app = ModbusReaderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()