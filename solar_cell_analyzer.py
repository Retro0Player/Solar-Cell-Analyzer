import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import pyvisa
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import threading
import time
import csv
from datetime import datetime
import os
import sys  # Dinamik yol için eklendi

def resource_path(relative_path):
    """ PyInstaller ile derlendiğinde dosya yolunu bulmayı sağlar """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class SolarCellAnalyzerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Solar Cell I-V Analyzer")
        self.root.geometry("1400x900")
        
        # === İKON AYARI ===
        try:
            # icon.ico dosyasının hem uygulama içinde hem masaüstünde gözükmesi için
            img_path = resource_path("icon.ico")
            self.root.iconbitmap(img_path)
        except Exception as e:
            print(f"İkon yüklenemedi: {e}")

        self.keithley = None
        self.is_measuring = False
        
        # Create main container
        main_frame = ttk.Frame(root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(3, weight=1)   # log row expands to fill space
        
        # ===== CONNECTION SECTION =====
        connection_frame = ttk.LabelFrame(main_frame, text="Device Connection", padding="10")
        connection_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(connection_frame, text="GPIB Address:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.gpib_entry = ttk.Entry(connection_frame, width=20)
        self.gpib_entry.insert(0, "GPIB0::24::INSTR")
        self.gpib_entry.grid(row=0, column=1, padx=5)
        
        self.connect_btn = ttk.Button(connection_frame, text="Connect", command=self.connect_device)
        self.connect_btn.grid(row=0, column=2, padx=5)
        
        self.disconnect_btn = ttk.Button(connection_frame, text="Disconnect", command=self.disconnect_device, state=tk.DISABLED)
        self.disconnect_btn.grid(row=0, column=3, padx=5)
        
        self.status_label = ttk.Label(connection_frame, text="Status: Not Connected", foreground="red")
        self.status_label.grid(row=0, column=4, padx=20)
        
        # Wire Configuration Selection
        wire_frame = ttk.Frame(connection_frame)
        wire_frame.grid(row=1, column=0, columnspan=5, pady=10)
        
        ttk.Label(wire_frame, text="Wire Configuration:", font=('Arial', 9, 'bold')).pack(side=tk.LEFT, padx=5)
        
        self.wire_mode = tk.StringVar(value="2-WIRE")
        ttk.Radiobutton(wire_frame, text="2-Wire", variable=self.wire_mode, value="2-WIRE").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(wire_frame, text="4-Wire (Kelvin)", variable=self.wire_mode, value="4-WIRE").pack(side=tk.LEFT, padx=10)
        
        # ===== PARAMETERS SECTION =====
        params_frame = ttk.LabelFrame(main_frame, text="Measurement Parameters", padding="10")
        params_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N), pady=5, padx=(0, 5))
        
        ttk.Label(params_frame, text="Light Intensity (kW/m²):").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.intensity_entry = ttk.Entry(params_frame, width=15)
        self.intensity_entry.insert(0, "1.0")
        self.intensity_entry.grid(row=0, column=1, pady=5, padx=5)
        
        ttk.Label(params_frame, text="Cell Area (cm²):").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.area_entry = ttk.Entry(params_frame, width=15)
        self.area_entry.insert(0, "1.0")
        self.area_entry.grid(row=1, column=1, pady=5, padx=5)
        
        ttk.Label(params_frame, text="Voltage Step (V):").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.step_entry = ttk.Entry(params_frame, width=15)
        self.step_entry.insert(0, "0.1")
        self.step_entry.grid(row=2, column=1, pady=5, padx=5)
        
        ttk.Label(params_frame, text="Compliance Current (A):").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.compliance_entry = ttk.Entry(params_frame, width=15)
        self.compliance_entry.insert(0, "1")
        self.compliance_entry.grid(row=3, column=1, pady=5, padx=5)
        
        # ===== CONTROL BUTTONS =====
        self.measure_voc_btn = ttk.Button(params_frame, text="Measure Voc", command=self.measure_voc)
        self.measure_voc_btn.grid(row=4, column=0, columnspan=2, pady=10, sticky=(tk.W, tk.E))
        
        self.start_scan_btn = ttk.Button(params_frame, text="Start I-V Scan", command=self.start_iv_scan, state=tk.DISABLED)
        self.start_scan_btn.grid(row=5, column=0, columnspan=2, pady=5, sticky=(tk.W, tk.E))
        
        self.stop_btn = ttk.Button(params_frame, text="Stop", command=self.stop_measurement, state=tk.DISABLED)
        self.stop_btn.grid(row=6, column=0, columnspan=2, pady=5, sticky=(tk.W, tk.E))
        
        # SAVE DATA BUTTON
        self.save_btn = ttk.Button(params_frame, text="Save Data as CSV", command=self.save_to_csv, state=tk.DISABLED)
        self.save_btn.grid(row=7, column=0, columnspan=2, pady=10, sticky=(tk.W, tk.E))
        
        # ===== RESULTS SECTION =====
        results_frame = ttk.LabelFrame(main_frame, text="Measurement Results", padding="10")
        results_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N), pady=5, padx=(0, 5))
        
        self.voc_label = ttk.Label(results_frame, text="Voc: -- V", font=('Arial', 10, 'bold'))
        self.voc_label.grid(row=0, column=0, sticky=tk.W, pady=3)
        
        self.isc_label = ttk.Label(results_frame, text="Isc: -- mA", font=('Arial', 10, 'bold'))
        self.isc_label.grid(row=1, column=0, sticky=tk.W, pady=3)
        
        self.pmax_label = ttk.Label(results_frame, text="Pmax: -- mW", font=('Arial', 10, 'bold'))
        self.pmax_label.grid(row=2, column=0, sticky=tk.W, pady=3)
        
        self.ff_label = ttk.Label(results_frame, text="Fill Factor: -- %", font=('Arial', 10, 'bold'))
        self.ff_label.grid(row=3, column=0, sticky=tk.W, pady=3)
        
        self.eff_label = ttk.Label(results_frame, text="Efficiency: -- %", font=('Arial', 10, 'bold'))
        self.eff_label.grid(row=4, column=0, sticky=tk.W, pady=3)
        
        # ===== LOG SECTION =====
        log_frame = ttk.LabelFrame(main_frame, text="Log", padding="5")
        log_frame.grid(row=3, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5, padx=(0, 5))
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=6, width=40, state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # ===== PLOT SECTION =====
        plot_frame = ttk.LabelFrame(main_frame, text="I-V Characteristics", padding="5")
        plot_frame.grid(row=1, column=1, rowspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        # Create figure with proper margins
        self.fig = plt.figure(figsize=(11, 9))
        
        # Manual positioning to ensure axes are visible
        self.ax_main = self.fig.add_axes([0.08, 0.55, 0.72, 0.38])
        self.ax_iv = self.fig.add_axes([0.08, 0.08, 0.35, 0.35])
        self.ax_pv = self.fig.add_axes([0.52, 0.08, 0.35, 0.35])
        
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        self.clear_plot()
        
        # Data storage
        self.voltage_data = []
        self.current_data = []
        self.power_data = []
        self.Voc = None

        # ===== STATUS BAR / FOOTER =====
        # Separator line for visual distinction
        separator = ttk.Separator(root, orient='horizontal')
        separator.grid(row=1, column=0, sticky=(tk.W, tk.E))

        footer_frame = tk.Frame(root, bg='#2b2b2b', height=28)
        footer_frame.grid(row=2, column=0, sticky=(tk.W, tk.E))
        footer_frame.grid_propagate(False)

        # Left side: software label
        sw_label = tk.Label(
            footer_frame,
            text="Solar Cell I-V Analyzer  v1.0",
            bg='#2b2b2b',
            fg='#888888',
            font=('Courier', 8),
            anchor='w'
        )
        sw_label.pack(side=tk.LEFT, padx=10)

        # Right side: copyright / attribution
        credit_label = tk.Label(
            footer_frame,
            text="© 2026 YTU Glass Research Group  —  Yıldız Technical University, Department of Metallurgical & Materials Engineering",
            bg='#2b2b2b',
            fg='#aaaaaa',
            font=('Courier', 8),
            anchor='e'
        )
        credit_label.pack(side=tk.RIGHT, padx=10)

        # Adjust root row weights so footer stays fixed at bottom
        root.rowconfigure(0, weight=1)
        root.rowconfigure(1, weight=0)
        root.rowconfigure(2, weight=0)

    def log(self, message):
        """Add message to log window"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def configure_wire_mode(self):
        """Configure Keithley for selected wire mode"""
        mode = self.wire_mode.get()
        if mode == "4-WIRE":
            self.keithley.write(':SYST:RSEN ON')
            self.log("→ 4-Wire mode: Remote sensing ON")
        else:
            self.keithley.write(':SYST:RSEN OFF')
            self.log("→ 2-Wire mode: Local sensing")
    
    def connect_device(self):
        """Connect to Keithley device"""
        try:
            rm = pyvisa.ResourceManager()
            gpib_address = self.gpib_entry.get()
            self.keithley = rm.open_resource(gpib_address)
            self.keithley.timeout = 10000
            
            self.keithley.write('*RST')
            time.sleep(0.5)
            idn = self.keithley.query('*IDN?')
            
            self.log(f"Connected: {idn.strip()}")
            self.log(f"Wire mode: {self.wire_mode.get()}")
            self.status_label.config(text="Status: Connected", foreground="green")
            self.connect_btn.config(state=tk.DISABLED)
            self.disconnect_btn.config(state=tk.NORMAL)
            self.measure_voc_btn.config(state=tk.NORMAL)
            
        except Exception as e:
            messagebox.showerror("Connection Error", f"Failed:\n{str(e)}")
            self.log(f"ERROR: {str(e)}")
    
    def disconnect_device(self):
        """Disconnect from device"""
        try:
            if self.keithley:
                self.keithley.write(':OUTP OFF')
                self.keithley.write(':SYST:LOC')
                self.keithley.close()
                self.keithley = None
            
            self.status_label.config(text="Status: Not Connected", foreground="red")
            self.connect_btn.config(state=tk.NORMAL)
            self.disconnect_btn.config(state=tk.DISABLED)
            self.measure_voc_btn.config(state=tk.DISABLED)
            self.start_scan_btn.config(state=tk.DISABLED)
            self.log("Disconnected")
            
        except Exception as e:
            self.log(f"Disconnect error: {str(e)}")
    
    def measure_voc(self):
        """Measure open circuit voltage"""
        if not self.keithley:
            messagebox.showwarning("Warning", "Connect device first")
            return
        
        def measure():
            try:
                self.log("="*40)
                self.log("Measuring Voc...")
                compliance = float(self.compliance_entry.get())
                
                # Reset and configure wire mode
                self.keithley.write('*RST')
                time.sleep(0.3)
                self.configure_wire_mode()
                
                # Source ZERO current (open circuit)
                self.keithley.write(':SOUR:FUNC CURR')
                self.keithley.write(':SOUR:CURR:MODE FIXED')
                self.keithley.write(':SOUR:CURR:LEV 0')
                
                # Measure voltage
                self.keithley.write(':SENS:FUNC "VOLT"')
                self.keithley.write(':SENS:VOLT:RANG:AUTO ON')
                
                # Higher precision for 4-wire
                if self.wire_mode.get() == "4-WIRE":
                    self.keithley.write(':SENS:VOLT:NPLC 5')
                else:
                    self.keithley.write(':SENS:VOLT:NPLC 1')
                
                self.keithley.write(f':SENS:CURR:PROT {compliance}')
                self.keithley.write(':FORM:ELEM VOLT')
                
                # Turn on and wait for stabilization
                self.keithley.write(':OUTP ON')
                time.sleep(2)
                
                # Read voltage
                voc_str = self.keithley.query(':READ?')
                self.Voc = float(voc_str.strip())
                
                self.keithley.write(':OUTP OFF')
                
                self.voc_label.config(text=f"Voc: {self.Voc:.4f} V")
                self.log(f"✓ Voc = {self.Voc:.4f} V")
                self.log("="*40)
                self.start_scan_btn.config(state=tk.NORMAL)
                
            except Exception as e:
                messagebox.showerror("Error", f"Voc failed:\n{str(e)}")
                self.log(f"ERROR: {str(e)}")
        
        thread = threading.Thread(target=measure)
        thread.daemon = True
        thread.start()
    
    def start_iv_scan(self):
        """Start I-V scan"""
        if not self.keithley or self.Voc is None:
            messagebox.showwarning("Warning", "Measure Voc first")
            return
        
        self.is_measuring = True
        self.start_scan_btn.config(state=tk.DISABLED)
        self.measure_voc_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        
        def scan():
            try:
                step_v = float(self.step_entry.get())
                compliance = float(self.compliance_entry.get())
                
                start_v = 0
                end_v = abs(self.Voc) + step_v
                
                self.voltage_data = []
                self.current_data = []
                self.power_data = []
                
                self.log("="*40)
                self.log(f"I-V Scan: {start_v}V → {end_v:.2f}V")
                self.log(f"Mode: {self.wire_mode.get()}")
                
                # Setup Keithley
                self.keithley.write('*RST')
                time.sleep(0.3)
                self.configure_wire_mode()
                
                self.keithley.write(':SOUR:FUNC VOLT')
                self.keithley.write(':SOUR:VOLT:MODE FIXED')
                self.keithley.write(':SENS:FUNC "CURR"')
                self.keithley.write(':SENS:CURR:RANG:AUTO ON')
                
                # Higher precision for 4-wire
                if self.wire_mode.get() == "4-WIRE":
                    self.keithley.write(':SENS:CURR:NPLC 3')
                    delay = 0.2
                else:
                    self.keithley.write(':SENS:CURR:NPLC 1')
                    delay = 0.15
                
                self.keithley.write(f':SENS:CURR:PROT {compliance}')
                self.keithley.write(':FORM:ELEM CURR')
                
                voltages = np.arange(start_v, end_v, step_v)
                
                for i, v in enumerate(voltages):
                    if not self.is_measuring:
                        break
                    
                    self.keithley.write(f':SOUR:VOLT:LEV {v}')
                    self.keithley.write(':OUTP ON')
                    time.sleep(delay)
                    
                    current_str = self.keithley.query(':READ?')
                    current = abs(float(current_str.strip()))
                    power = v * current
                    
                    self.voltage_data.append(v)
                    self.current_data.append(current)
                    self.power_data.append(power)
                    
                    if (i+1) % 5 == 0:
                        self.log(f"{i+1}/{len(voltages)} points")
                    
                    self.root.after(0, self.update_plot)
                
                self.keithley.write(':OUTP OFF')
                
                if self.is_measuring:
                    self.calculate_results()
                    self.log("✓ Scan complete!")
                    self.log("="*40)
                    # Enable save button after successful scan
                    self.save_btn.config(state=tk.NORMAL)
                
            except Exception as e:
                messagebox.showerror("Error", f"Scan failed:\n{str(e)}")
                self.log(f"ERROR: {str(e)}")
            
            finally:
                self.is_measuring = False
                self.start_scan_btn.config(state=tk.NORMAL)
                self.measure_voc_btn.config(state=tk.NORMAL)
                self.stop_btn.config(state=tk.DISABLED)
        
        thread = threading.Thread(target=scan)
        thread.daemon = True
        thread.start()
    
    def stop_measurement(self):
        """Stop measurement"""
        self.is_measuring = False
        try:
            if self.keithley:
                self.keithley.write(':OUTP OFF')
        except:
            pass
    
    def save_to_csv(self):
        """Save measurement data to CSV file"""
        if len(self.voltage_data) < 2:
            messagebox.showwarning("No Data", "No measurement data to save!")
            return
        
        try:
            # Generate default filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_filename = f"SolarCell_IV_{timestamp}.csv"
            
            # Open save dialog
            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                initialfile=default_filename,
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
                title="Save I-V Data"
            )
            
            if not filename:  # User cancelled
                return
            
            # Prepare data
            V = np.array(self.voltage_data)
            I = np.array(self.current_data)
            P = np.array(self.power_data)
            
            # Calculate parameters
            Isc = I[0]
            max_idx = np.argmax(P)
            Pmax = P[max_idx]
            Vmp = V[max_idx]
            Imp = I[max_idx]
            FF = (Pmax / (abs(self.Voc) * Isc)) * 100 if (self.Voc * Isc) > 0 else 0
            
            intensity_kW_m2 = float(self.intensity_entry.get())
            area_cm2 = float(self.area_entry.get())
            Pin = intensity_kW_m2 * area_cm2 * 0.1
            Efficiency = (Pmax / Pin) * 100 if Pin > 0 else 0
            
            # Write to CSV
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                
                # Header - Measurement Information
                writer.writerow(['Solar Cell I-V Measurement Data'])
                writer.writerow(['Laboratory', 'YTU Glass Research Group'])
                writer.writerow(['Institution', 'Yildiz Technical University, Department of Metallurgical & Materials Engineering'])
                writer.writerow(['Date/Time', datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
                writer.writerow(['Wire Configuration', self.wire_mode.get()])
                writer.writerow([])
                
                # Measurement Parameters
                writer.writerow(['Measurement Parameters'])
                writer.writerow(['Light Intensity (kW/m²)', intensity_kW_m2])
                writer.writerow(['Cell Area (cm²)', area_cm2])
                writer.writerow(['Voltage Step (V)', float(self.step_entry.get())])
                writer.writerow(['Compliance Current (A)', float(self.compliance_entry.get())])
                writer.writerow([])
                
                # Results Summary
                writer.writerow(['Results Summary'])
                writer.writerow(['Voc (V)', f'{self.Voc:.6f}'])
                writer.writerow(['Isc (A)', f'{Isc:.6f}'])
                writer.writerow(['Isc (mA)', f'{Isc*1000:.4f}'])
                writer.writerow(['Vmp (V)', f'{Vmp:.6f}'])
                writer.writerow(['Imp (A)', f'{Imp:.6f}'])
                writer.writerow(['Imp (mA)', f'{Imp*1000:.4f}'])
                writer.writerow(['Pmax (W)', f'{Pmax:.6f}'])
                writer.writerow(['Pmax (mW)', f'{Pmax*1000:.4f}'])
                writer.writerow(['Fill Factor (%)', f'{FF:.2f}'])
                writer.writerow(['Efficiency (%)', f'{Efficiency:.2f}'])
                writer.writerow([])
                
                # Data Table Header
                writer.writerow(['Measurement Data'])
                writer.writerow(['Point', 'Voltage (V)', 'Current (A)', 'Current (mA)', 'Power (W)', 'Power (mW)'])
                
                # Data rows
                for i, (v, curr, pwr) in enumerate(zip(V, I, P), 1):
                    writer.writerow([
                        i,
                        f'{v:.6f}',
                        f'{curr:.6f}',
                        f'{curr*1000:.4f}',
                        f'{pwr:.6f}',
                        f'{pwr*1000:.4f}'
                    ])
            
            self.log(f"✓ Data saved to: {os.path.basename(filename)}")
            messagebox.showinfo("Success", f"Data saved successfully!\n\n{os.path.basename(filename)}")
            
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save data:\n{str(e)}")
            self.log(f"ERROR saving: {str(e)}")
    
    def calculate_results(self):
        """Calculate parameters"""
        if len(self.voltage_data) < 2:
            return
        
        try:
            V = np.array(self.voltage_data)
            I = np.array(self.current_data)
            P = np.array(self.power_data)
            
            Isc = I[0]
            Isc_mA = Isc * 1000
            max_idx = np.argmax(P)
            Pmax = P[max_idx]
            Pmax_mW = Pmax * 1000
            Vmp = V[max_idx]
            
            FF = (Pmax / (abs(self.Voc) * Isc)) * 100 if (self.Voc * Isc) > 0 else 0
            
            # Unit conversion: kW/m² to W/cm²
            # 1 kW/m² = 0.1 W/cm²
            intensity_kW_m2 = float(self.intensity_entry.get())
            area_cm2 = float(self.area_entry.get())
            Pin = intensity_kW_m2 * area_cm2 * 0.1  # Power in Watts
            Efficiency = (Pmax / Pin) * 100 if Pin > 0 else 0
            
            self.isc_label.config(text=f"Isc: {Isc_mA:.4f} mA")
            self.pmax_label.config(text=f"Pmax: {Pmax_mW:.4f} mW")
            self.ff_label.config(text=f"Fill Factor: {FF:.2f} %")
            self.eff_label.config(text=f"Efficiency: {Efficiency:.2f} %")
            
            self.log(f"Isc: {Isc_mA:.4f} mA")
            self.log(f"Pmax: {Pmax_mW:.4f} mW @ {Vmp:.2f}V")
            self.log(f"FF: {FF:.2f}%")
            self.log(f"Eff: {Efficiency:.2f}%")
            
        except Exception as e:
            self.log(f"Calc error: {str(e)}")
    
    def clear_plot(self):
        """Clear plots"""
        for ax in [self.ax_main, self.ax_iv, self.ax_pv]:
            ax.clear()
            ax.grid(True, alpha=0.3)
        
        self.ax_main.set_title('Solar Cell I-V Curve', fontsize=12, fontweight='bold')
        self.ax_main.set_xlabel('Voltage (V)', fontsize=10)
        self.ax_main.set_ylabel('Current (mA)', fontsize=10)
        
        self.ax_iv.set_title('I-V Detail', fontsize=10)
        self.ax_iv.set_xlabel('V (V)', fontsize=9)
        self.ax_iv.set_ylabel('I (mA)', fontsize=9)
        
        self.ax_pv.set_title('P-V Detail', fontsize=10)
        self.ax_pv.set_xlabel('V (V)', fontsize=9)
        self.ax_pv.set_ylabel('P (mW)', fontsize=9)
        
        self.canvas.draw()
    
    def update_plot(self):
        """Update plots"""
        if len(self.voltage_data) < 2:
            return
        
        V = np.array(self.voltage_data)
        I = np.array(self.current_data)
        P = np.array(self.power_data)
        
        max_idx = np.argmax(P)
        Pmax = P[max_idx]
        Vmp = V[max_idx]
        Isc = I[0] if len(I) > 0 else 0
        
        # === MAIN PLOT ===
        self.ax_main.clear()
        I_mA = I * 1000
        
        self.ax_main.plot(V, I_mA, 'r-', linewidth=2.5)
        self.ax_main.set_xlabel('Voltage (V)', fontsize=10)
        self.ax_main.set_ylabel('Current (mA)', fontsize=10)
        self.ax_main.grid(True, alpha=0.3)
        
        if Isc > 0:
            Isc_mA = Isc * 1000
            self.ax_main.plot(V[0], Isc_mA, 'go', markersize=8)
            self.ax_main.text(V[0]*1.05, Isc_mA*1.05, f'Isc', color='green', fontweight='bold', fontsize=8)
        
        if self.Voc and Isc > 0:
            FF = (Pmax / (abs(self.Voc) * Isc)) * 100
            intensity_kW_m2 = float(self.intensity_entry.get())
            area_cm2 = float(self.area_entry.get())
            Pin = intensity_kW_m2 * area_cm2 * 0.1
            Eff = (Pmax / Pin) * 100 if Pin > 0 else 0
            wire_text = f" [{self.wire_mode.get()}]"
            self.ax_main.set_title(f'Solar Cell I-V Curve{wire_text} | Eff: {Eff:.2f}% | FF: {FF:.2f}%', 
                                  fontsize=11, fontweight='bold')
        
        # === I-V DETAIL ===
        self.ax_iv.clear()
        self.ax_iv.plot(V, I_mA, 'r-', linewidth=2)
        self.ax_iv.set_title('I-V Detail', fontsize=10)
        self.ax_iv.set_xlabel('V (V)', fontsize=9)
        self.ax_iv.set_ylabel('I (mA)', fontsize=9)
        self.ax_iv.grid(True, alpha=0.3)
        
        # === P-V DETAIL ===
        self.ax_pv.clear()
        P_mW = P * 1000
        Pmax_mW = Pmax * 1000
        self.ax_pv.plot(V, P_mW, 'b-', linewidth=2)
        self.ax_pv.plot(Vmp, Pmax_mW, 'ro', markersize=8)
        self.ax_pv.annotate(f'Pmax\n{Pmax_mW:.4f}mW', xy=(Vmp, Pmax_mW), 
                           xytext=(Vmp, Pmax_mW*1.2), fontsize=8, fontweight='bold',
                           ha='center', color='blue',
                           bbox=dict(boxstyle='round', facecolor='yellow', alpha=0.8),
                           arrowprops=dict(arrowstyle='->', color='blue', lw=1.5))
        self.ax_pv.set_title('P-V Detail', fontsize=10)
        self.ax_pv.set_xlabel('V (V)', fontsize=9)
        self.ax_pv.set_ylabel('P (mW)', fontsize=9)
        self.ax_pv.grid(True, alpha=0.3)
        
        self.canvas.draw()

def main():
    root = tk.Tk()
    app = SolarCellAnalyzerGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()