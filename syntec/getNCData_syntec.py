"""
机床坐标读取工具 - Modbus TCP 客户端
专为新代控制器设计：1个寄存器号 = 32位数据，需读取2个Modbus寄存器
"""

import tkinter as tk
from tkinter import ttk, messagebox
import socket
import struct
import threading


class ModbusReaderGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("新代机床坐标读取工具")
        self.root.geometry("650x450")
        self.root.resizable(True, True)
        
        # 创建界面
        self.create_widgets()
        
    def create_widgets(self):
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # === 第一行：连接配置 ===
        ttk.Label(main_frame, text="控制器配置:", font=('', 10, 'bold')).grid(
            row=0, column=0, sticky=tk.W, pady=(0,5))
        
        config_frame = ttk.Frame(main_frame)
        config_frame.grid(row=0, column=1, sticky=tk.W, pady=(0,5))
        
        ttk.Label(config_frame, text="IP:").pack(side=tk.LEFT)
        self.ip_entry = ttk.Entry(config_frame, width=15)
        self.ip_entry.pack(side=tk.LEFT, padx=5)
        self.ip_entry.insert(0, "192.168.1.100")
        
        ttk.Label(config_frame, text="端口:").pack(side=tk.LEFT, padx=(10,0))
        self.port_entry = ttk.Entry(config_frame, width=8)
        self.port_entry.pack(side=tk.LEFT, padx=5)
        self.port_entry.insert(0, "502")
        
        ttk.Label(config_frame, text="站号:").pack(side=tk.LEFT, padx=(10,0))
        self.slave_entry = ttk.Entry(config_frame, width=5)
        self.slave_entry.pack(side=tk.LEFT, padx=5)
        self.slave_entry.insert(0, "1")
        
        # 提示信息
        ttk.Label(main_frame, text="", foreground="gray").grid(row=1, column=1, sticky=tk.W)
        
        # === 第二行：新代寄存器地址 ===
        ttk.Label(main_frame, text="新代寄存器号:", font=('', 10, 'bold')).grid(
            row=2, column=0, sticky=tk.W, pady=5)
        
        self.addr_entry = ttk.Entry(main_frame, width=50)
        self.addr_entry.grid(row=2, column=1, sticky=tk.W, pady=5)
        self.addr_entry.insert(0, "701,702,703,704,705")
        
        ttk.Label(main_frame, 
                  text="(新代寄存器号，每个=32位数据，用逗号隔开，如: 701,702,703)",
                  foreground="gray").grid(row=3, column=1, sticky=tk.W)
        
        # 显示映射后的 Modbus 地址
        self.map_label = ttk.Label(main_frame, text="", foreground="blue")
        self.map_label.grid(row=4, column=1, sticky=tk.W, pady=(0,5))
        
        # 绑定地址输入事件，实时显示映射
        self.addr_entry.bind('<KeyRelease>', self.update_map_display)
        
        # === 第三行：倍率 ===
        ttk.Label(main_frame, text="倍率:", font=('', 10, 'bold')).grid(
            row=5, column=0, sticky=tk.W, pady=5)
        
        scale_frame = ttk.Frame(main_frame)
        scale_frame.grid(row=5, column=1, sticky=tk.W, pady=5)
        
        self.scale_entry = ttk.Entry(scale_frame, width=15)
        self.scale_entry.pack(side=tk.LEFT)
        self.scale_entry.insert(0, "1.0")
        
        ttk.Label(scale_frame, text="  (原始32位整数值 × 倍率 = 输出值)", 
                  foreground="gray").pack(side=tk.LEFT, padx=(10,0))
        
        # === 第四行：数据类型选择 ===
        ttk.Label(main_frame, text="数据类型:", font=('', 10, 'bold')).grid(
            row=6, column=0, sticky=tk.W, pady=5)
        
        self.data_type = ttk.Combobox(main_frame, 
            values=[
                "int32 (有符号32位整数)",
                "uint32 (无符号32位整数)",
                "float32 (单精度浮点数)"
            ], 
            width=30)
        self.data_type.grid(row=6, column=1, sticky=tk.W, pady=5)
        self.data_type.current(0)  # 默认 int32
        
        ttk.Label(main_frame, 
                  text="(选择如何解析2个Modbus寄存器的32位数据)",
                  foreground="gray").grid(row=7, column=1, sticky=tk.W)
        
        # === 字节顺序选择 ===
        ttk.Label(main_frame, text="字节顺序:", font=('', 10, 'bold')).grid(
            row=8, column=0, sticky=tk.W, pady=5)
        
        self.byte_order = ttk.Combobox(main_frame,
            values=[
                "ABCD (大端: 高16位在前)",
                "BADC (中端: 高低16位交换)",
                "CDAB (中端: 高低字节交换)", 
                "DCBA (小端: 完全反转)"
            ],
            width=30)
        self.byte_order.grid(row=8, column=1, sticky=tk.W, pady=5)
        self.byte_order.current(0)
        
        ttk.Label(main_frame,
                  text="(Modbus标准是大端ABCD，新代可能使用DCBA小端，请根据实际选择)",
                  foreground="gray").grid(row=9, column=1, sticky=tk.W)
        
        # === 获取按钮 ===
        self.fetch_btn = ttk.Button(main_frame, text="获取", 
                                     command=self.fetch_values, width=20)
        self.fetch_btn.grid(row=10, column=0, columnspan=2, pady=15)
        
        # === 状态栏 ===
        self.status_var = tk.StringVar()
        self.status_var.set("就绪")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, 
                                relief=tk.SUNKEN, anchor=tk.W)
        status_bar.grid(row=11, column=0, columnspan=2, sticky=tk.EW, pady=(10,0))
        
        # === 结果区域 ===
        ttk.Label(main_frame, text="读取结果:", font=('', 10, 'bold')).grid(
            row=12, column=0, sticky=tk.W, pady=(15,5))
        
        result_frame = ttk.Frame(main_frame)
        result_frame.grid(row=13, column=0, columnspan=2, sticky=tk.EW, pady=5)
        
        # 结果文本框
        self.result_text = tk.Text(result_frame, height=12, width=75, wrap=tk.WORD)
        scrollbar = ttk.Scrollbar(result_frame, orient=tk.VERTICAL, 
                                   command=self.result_text.yview)
        self.result_text.configure(yscrollcommand=scrollbar.set)
        
        self.result_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 复制按钮
        copy_btn = ttk.Button(main_frame, text="复制结果", command=self.copy_result)
        copy_btn.grid(row=14, column=1, sticky=tk.E, pady=5)
        
        # 配置网格权重
        main_frame.columnconfigure(1, weight=1)
        result_frame.columnconfigure(0, weight=1)
        
        # 初始化映射显示
        self.update_map_display()
    
    def update_map_display(self, event=None):
        """实时显示新代寄存器号到 Modbus 地址的映射"""
        addr_text = self.addr_entry.get().strip()
        if not addr_text:
            self.map_label.config(text="")
            return
        
        try:
            addresses = []
            for part in addr_text.split(','):
                part = part.strip()
                if part:
                    addr = int(part)
                    # 新代寄存器号 → Modbus 起始地址
                    modbus_addr = addr * 2
                    addresses.append(f"{addr}→0x{modbus_addr:04X}({modbus_addr})")
            
            if addresses:
                self.map_label.config(text="Modbus映射: " + ", ".join(addresses))
            else:
                self.map_label.config(text="")
        except ValueError:
            self.map_label.config(text="地址格式错误")
    
    def newda_reg_to_modbus_start(self, newda_reg):
        """新代寄存器号 → Modbus 起始地址"""
        return newda_reg * 2
    
    def newda_reg_to_modbus_count(self):
        """每个新代寄存器需要读取2个Modbus寄存器"""
        return 2
    
    def build_modbus_read_request(self, slave_id, start_addr, count):
        """
        构建 Modbus TCP 读多个寄存器报文
        功能码 03: 读保持寄存器
        """
        transaction_id = 0x0000
        protocol_id = 0x0000
        length = 0x0006  # 后续6字节
        unit_id = slave_id
        function_code = 0x03  # 读保持寄存器
        
        request = struct.pack('>HHHBBHH',
            transaction_id,
            protocol_id,
            length,
            unit_id,
            function_code,
            start_addr,
            count
        )
        return request
    
    def parse_modbus_response(self, response, expected_count):
        """
        解析 Modbus TCP 响应，返回原始16位寄存器值列表
        """
        if len(response) < 9:
            return None, "响应长度不足"
        
        func_code = response[7]
        if func_code & 0x80:
            error_code = response[8]
            return None, f"Modbus错误，错误码: {error_code}"
        
        if func_code != 0x03:
            return None, f"未知功能码: 0x{func_code:02X}"
        
        byte_count = response[8]
        expected_bytes = expected_count * 2
        if byte_count != expected_bytes:
            return None, f"数据长度不符: 期望{expected_bytes}字节，收到{byte_count}字节"
        
        # 解析16位寄存器值
        values = []
        for i in range(expected_count):
            high = response[9 + i*2]
            low = response[9 + i*2 + 1]
            value = (high << 8) | low
            values.append(value)
        
        return values, None
    
    def combine_32bit_value(self, high_reg, low_reg, data_type, byte_order):
        """
        将两个16位寄存器合并为32位值
        high_reg: 高地址寄存器的值（先读取的）
        low_reg:  低地址寄存器的值（后读取的）
        
        字节顺序说明:
        - ABCD (大端):   high<<16 | low      (Modbus标准)
        - BADC (中端):   low<<16 | high
        - CDAB (中端):   交换高低字节
        - DCBA (小端):   完全反转
        """
        # 先将每个16位值拆分为高低字节
        high_high = (high_reg >> 8) & 0xFF
        high_low = high_reg & 0xFF
        low_high = (low_reg >> 8) & 0xFF
        low_low = low_reg & 0xFF
        
        if byte_order == "ABCD (大端: 高16位在前)":
            # 标准大端: [high_high, high_low, low_high, low_low]
            combined = (high_reg << 16) | low_reg
        elif byte_order == "BADC (中端: 高低16位交换)":
            # BADC: [low_high, low_low, high_high, high_low]
            combined = (low_reg << 16) | high_reg
        elif byte_order == "CDAB (中端: 高低字节交换)":
            # CDAB: [high_low, high_high, low_low, low_high]
            combined = ((high_low << 24) | (high_high << 16) | 
                       (low_low << 8) | low_high)
        elif byte_order == "DCBA (小端: 完全反转)":
            # DCBA: [low_low, low_high, high_low, high_high]
            combined = ((low_low << 24) | (low_high << 16) | 
                       (high_low << 8) | high_high)
        else:
            combined = (high_reg << 16) | low_reg
        
        # 根据数据类型解析
        if data_type == "int32 (有符号32位整数)":
            # 将32位无符号转为有符号
            if combined >= 0x80000000:
                combined = combined - 0x100000000
            return combined
        elif data_type == "uint32 (无符号32位整数)":
            return combined
        elif data_type == "float32 (单精度浮点数)":
            # 将32位整数位模式解析为浮点数
            import struct
            return struct.unpack('f', struct.pack('I', combined & 0xFFFFFFFF))[0]
        else:
            return combined
    
    def read_newda_registers(self, host, port, slave_id, newda_addresses, 
                              data_type, byte_order):
        """
        读取新代寄存器（32位）
        newda_addresses: 新代寄存器号列表，如 [701, 702, 703]
        """
        results = {}
        
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(3.0)
            sock.connect((host, port))
            
            for newda_addr in newda_addresses:
                # 计算 Modbus 起始地址和需要读取的寄存器数
                modbus_start = self.newda_reg_to_modbus_start(newda_addr)
                modbus_count = self.newda_reg_to_modbus_count()
                
                # 构建并发送请求
                request = self.build_modbus_read_request(slave_id, modbus_start, modbus_count)
                sock.sendall(request)
                
                # 接收响应（2个寄存器 = 4字节数据 + 9字节头部 = 13字节）
                response = sock.recv(256)
                
                # 解析16位寄存器值
                raw_values, error = self.parse_modbus_response(response, modbus_count)
                
                if error:
                    results[newda_addr] = {'error': error, 'raw': None}
                else:
                    # 合并为32位值（注意Modbus地址顺序：起始地址对应高16位）
                    high_word = raw_values[0]  # 起始地址（较低Modbus地址）是高16位
                    low_word = raw_values[1]   # 下一个Modbus地址是低16位
                    
                    combined = self.combine_32bit_value(high_word, low_word, 
                                                         data_type, byte_order)
                    results[newda_addr] = {
                        'raw_16bit': raw_values,
                        'raw_32bit': combined,
                        'value': combined
                    }
            
            sock.close()
            return results, None
            
        except socket.timeout:
            return None, "连接超时"
        except ConnectionRefusedError:
            return None, "连接被拒绝，请检查IP和端口"
        except Exception as e:
            return None, f"通信错误: {str(e)}"
    
    def fetch_values(self):
        """获取按钮点击事件"""
        self.fetch_btn.config(state=tk.DISABLED)
        self.status_var.set("正在读取...")
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(tk.END, "读取中，请稍候...\n")
        self.root.update()
        
        thread = threading.Thread(target=self._fetch_worker)
        thread.daemon = True
        thread.start()
    
    def _fetch_worker(self):
        """后台执行读取操作"""
        try:
            # 获取配置
            host = self.ip_entry.get().strip()
            port = int(self.port_entry.get().strip())
            slave_id = int(self.slave_entry.get().strip())
            scale = float(self.scale_entry.get().strip())
            data_type = self.data_type.get()
            byte_order = self.byte_order.get()
            
            # 解析新代寄存器地址列表
            addr_text = self.addr_entry.get().strip()
            newda_addresses = []
            for part in addr_text.split(','):
                part = part.strip()
                if part:
                    newda_addresses.append(int(part))
            
            if not newda_addresses:
                self.root.after(0, self._show_error, "请至少输入一个寄存器地址")
                return
            
            # 读取寄存器
            results, error = self.read_newda_registers(
                host, port, slave_id, newda_addresses, data_type, byte_order
            )
            
            if error:
                self.root.after(0, self._show_error, error)
                return
            
            # 构建结果文本
            result_lines = []
            result_lines.append("=" * 70)
            result_lines.append(f"读取时间: {self._get_current_time()}")
            result_lines.append(f"控制器: {host}:{port} (站号:{slave_id})")
            result_lines.append(f"数据类型: {data_type}")
            result_lines.append(f"字节顺序: {byte_order}")
            result_lines.append(f"倍率: {scale}")
            result_lines.append("=" * 70)
            result_lines.append("")
            result_lines.append("新代寄存器号 -> Modbus地址(16位) -> 32位原始值 -> 乘倍率后")
            result_lines.append("-" * 70)
            
            output_values = []
            for newda_addr in newda_addresses:
                modbus_addr = self.newda_reg_to_modbus_start(newda_addr)
                if newda_addr in results:
                    raw_32bit = results[newda_addr]['raw_32bit']
                    scaled_value = raw_32bit * scale
                    output_values.append(str(scaled_value))
                    
                    # 根据原始值大小选择显示格式
                    if scale == 1.0:
                        result_lines.append(f"  {newda_addr:4d}       → 0x{modbus_addr:04X}       → {raw_32bit}")
                    else:
                        result_lines.append(f"  {newda_addr:4d}       → 0x{modbus_addr:04X}       → {raw_32bit:12d}  → {scaled_value:.6f}")
                else:
                    result_lines.append(f"  {newda_addr:4d}       → 读取失败")
                    output_values.append("ERROR")
            
            result_lines.append("")
            result_lines.append("=" * 70)
            result_lines.append("输出结果（按地址顺序）:")
            result_lines.append(", ".join(output_values))
            result_lines.append("")
            result_lines.append("提示: 点击「复制结果」按钮可复制全部内容")
            
            result_text_content = "\n".join(result_lines)
            self.root.after(0, self._show_result, result_text_content)
            self.last_result = result_text_content
            
        except ValueError as e:
            self.root.after(0, self._show_error, f"输入格式错误: {str(e)}")
        except Exception as e:
            self.root.after(0, self._show_error, f"未知错误: {str(e)}")
        finally:
            self.root.after(0, self._enable_button)
    
    def _show_result(self, text):
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(1.0, text)
        self.status_var.set("读取完成")
    
    def _show_error(self, error_msg):
        self.result_text.delete(1.0, tk.END)
        self.result_text.insert(1.0, f"错误: {error_msg}")
        self.status_var.set("读取失败")
        messagebox.showerror("错误", error_msg)
    
    def _enable_button(self):
        self.fetch_btn.config(state=tk.NORMAL)
        self.status_var.set("就绪")
    
    def _get_current_time(self):
        import datetime
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def copy_result(self):
        if hasattr(self, 'last_result') and self.last_result:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.last_result)
            self.status_var.set("已复制到剪贴板")
        else:
            text = self.result_text.get(1.0, tk.END).strip()
            if text and not text.startswith("错误"):
                self.root.clipboard_clear()
                self.root.clipboard_append(text)
                self.status_var.set("已复制到剪贴板")
            else:
                self.status_var.set("没有可复制的内容")


def main():
    root = tk.Tk()
    app = ModbusReaderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()