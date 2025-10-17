import fitz        # PyMuPDF
import cv2         # OpenCV
import numpy as np
from PIL import Image
import os
import glob
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import List, Tuple

# ==============================================================================
# SECTION 1: CORE IMAGE PROCESSING FUNCTIONS (Kept for completeness)
# ==============================================================================

def pdf_to_images(pdf_path: str) -> List[np.ndarray]:
    """Converts each page of a PDF to an OpenCV image array (BGR format)."""
    try:
        doc = fitz.open(pdf_path)
    except Exception as e:
        print(f"[Core] Error opening PDF: {e}")
        return []
        
    images = []
    print(f"[Core] Total pages: {len(doc)}.")
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        matrix = fitz.Matrix(2.0, 2.0) # High resolution
        pix = page.get_pixmap(matrix=matrix)
        img_np = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        img_bgr = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)
        images.append(img_bgr)
    return images

def process_and_denoise(image: np.ndarray, h_value: int, c_value: int) -> np.ndarray:
    """Performs denoising and binary conversion (Black Text on White Background)."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    denoised_gray = cv2.fastNlMeansDenoising(
        gray, None, 
        h=float(h_value), # H must be float for cv2 function
        templateWindowSize=7, 
        searchWindowSize=21
    )
    final_clean_image = cv2.adaptiveThreshold(
        denoised_gray, 
        255, 
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
        cv2.THRESH_BINARY,  # White background, Black text
        11,  
        c_value   
    )
    return final_clean_image

def images_to_pdf(image_paths: List[str], output_pdf_path: str):
    """Combines a list of images into a single PDF file."""
    if not image_paths:
        raise Exception("No images to merge.")

    image_paths.sort(key=lambda x: int(os.path.basename(x).split('_')[-1].split('.')[0]))
    first_image = Image.open(image_paths[0]).convert('RGB')
    image_list = [Image.open(p).convert('RGB') for p in image_paths[1:]]

    first_image.save(
        output_pdf_path, 
        "PDF", 
        resolution=100.0,
        save_all=True, 
        append_images=image_list
    )

# ==============================================================================
# SECTION 2: MAIN PROCESSING LOGIC
# ==============================================================================

def run_denoise_process(input_file: str, output_file: str, h_value: int, c_value: int):
    
    temp_image_prefix = 'temp_cleaned_page_'
    temp_image_pattern = f'{temp_image_prefix}*.png'
    
    # Cleanup old temp files
    for file in glob.glob(temp_image_pattern):
        os.remove(file)
        
    print(f"[Core] Starting processing: {input_file} (H={h_value}, C={c_value})")

    # 1. Read PDF and convert to images
    page_images = pdf_to_images(input_file)
    if not page_images: 
        raise FileNotFoundError(f"Could not read any pages from {input_file}.")

    # 2. Denoise and process pages
    image_files_to_merge = []
    for i, img in enumerate(page_images):
        cleaned_image = process_and_denoise(img, h_value, c_value)
        output_filename = f'{temp_image_prefix}{i+1}.png'
        cv2.imwrite(output_filename, cleaned_image)
        image_files_to_merge.append(output_filename)

    # 3. Merge images back to PDF
    images_to_pdf(image_files_to_merge, output_file)
    
    # 4. Cleanup temp files
    for file in glob.glob(temp_image_pattern):
        os.remove(file)
    print(f"[Core] Processing complete. Output to: {output_file}")


# ==============================================================================
# SECTION 3: GUI INTERFACE (Tkinter)
# ==============================================================================

class DenoiseApp:
    def __init__(self, master):
        self.master = master
        master.title("Scanned Document Denoising Tool")

        # File path variable
        self.input_path = tk.StringVar(value='Select Input PDF File...')
        
        # --- H 參數設定 ---
        # 1. 內部 float 變數 (供滑桿使用)
        self.h_value_float = tk.DoubleVar(value=10.0) # 預設值 10.0
        # 2. 顯示用的 string 變數 (格式化到小數點後一位)
        self.h_value_str = tk.StringVar(value="10.0")
        
        # --- C 參數設定 ---
        # 1. 內部 float 變數 (供滑桿使用)
        self.c_value_float = tk.DoubleVar(value=5.0) # 預設值 5.0
        # 2. 顯示用的 string 變數 (格式化到小數點後一位)
        self.c_value_str = tk.StringVar(value="5.0")
        
        # 監聽 H 值和 C 值的變動，並格式化顯示
        self.h_value_float.trace_add("write", self.update_display)
        self.c_value_float.trace_add("write", self.update_display)
        
        self.create_widgets()

    def update_display(self, *args):
        """當滑桿移動時，將 H/C 值格式化到小數點後一位並更新顯示"""
        
        # 處理 H 值
        h_val = self.h_value_float.get()
        # 由於滑桿可能產生極小的浮點數誤差，使用 round() 確保數值正確性
        self.h_value_str.set(f"{round(h_val, 1):.1f}")
        
        # 處理 C 值
        c_val = self.c_value_float.get()
        self.c_value_str.set(f"{round(c_val, 1):.1f}")


    def create_widgets(self):
        main_frame = ttk.Frame(self.master, padding="15")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # --- Input File Setting (略) ---
        ttk.Label(main_frame, text="Input PDF File Path:").grid(row=0, column=0, sticky=tk.W, pady=5, columnspan=3)
        ttk.Entry(main_frame, textvariable=self.input_path, width=45, state='readonly').grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E))
        ttk.Button(main_frame, text="Browse...", command=self.browse_file).grid(row=1, column=2, sticky=tk.W)

        # --- Denoising Strength H (Slider) ---
        ttk.Label(main_frame, text="Denoising Strength (H):").grid(row=2, column=0, sticky=tk.W, pady=10)
        ttk.Label(main_frame, text="(Lower = More Detail | default: 10.0)").grid(row=2, column=1, sticky=tk.W, pady=10) 
        
        # 滑桿綁定到 self.h_value_float (DoubleVar)
        ttk.Scale(main_frame, variable=self.h_value_float, from_=5.0, to=35.0, orient=tk.HORIZONTAL, length=250).grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E))
        # 顯示欄位綁定到 self.h_value_str (格式化後的字串)
        ttk.Label(main_frame, textvariable=self.h_value_str, width=5).grid(row=3, column=2, sticky=tk.W)

        # --- Contrast C (Slider) ---
        ttk.Label(main_frame, text="Contrast Threshold (C):").grid(row=4, column=0, sticky=tk.W, pady=10)
        ttk.Label(main_frame, text="(Lower = Thicker Text | default: 5.0)").grid(row=4, column=1, sticky=tk.W, pady=10) 
        
        # 滑桿綁定到 self.c_value_float (DoubleVar)
        ttk.Scale(main_frame, variable=self.c_value_float, from_=1.0, to=15.0, orient=tk.HORIZONTAL, length=250).grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E))
        # 顯示欄位綁定到 self.c_value_str (格式化後的字串)
        ttk.Label(main_frame, textvariable=self.c_value_str, width=5).grid(row=5, column=2, sticky=tk.W)
        
        # --- Execute Button (略) ---
        ttk.Button(main_frame, text="Convert", command=self.run_process).grid(row=6, column=0, columnspan=3, pady=25)
        
        main_frame.columnconfigure(1, weight=1)

    def browse_file(self):
        # ... (保持不變) ...
        filename = filedialog.askopenfilename(defaultextension=".pdf", 
                                              filetypes=[("PDF files", "*.pdf")],
                                              title="Select Input PDF File")
        if filename:
            self.input_path.set(filename)

    def run_process(self):
        input_file = self.input_path.get()
        # 從 float 變數中獲取數值
        h = self.h_value_float.get() 
        c = self.c_value_float.get()
        
        # 確保 H 和 C 是浮點數
        h_float = float(f"{round(h, 1):.1f}")
        c_float = float(f"{round(c, 1):.1f}")


        if not os.path.exists(input_file) or not input_file.lower().endswith('.pdf'):
            messagebox.showerror("Error", "Please select a valid input PDF file first.")
            return
            
        output_file = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            initialfile=os.path.basename(input_file).replace('.pdf', '_cleaned.pdf'),
            filetypes=[("PDF files", "*.pdf")],
            title="Choose Output PDF Save Location"
        )
        
        if not output_file:
            return
            
        try:
            self.master.config(cursor="wait")
            
            # 呼叫核心處理流程
            # 注意：process_and_denoise 函式中的 c_value 應該是 int，所以我們將其四捨五入後轉為整數
            run_denoise_process(input_file, output_file, h_float, int(round(c_float))) 
            
            messagebox.showinfo("Complete", f"Document processing finished!\nOutput saved to:\n{output_file}")
            
        except Exception as e:
            messagebox.showerror("Processing Error", f"An error occurred during file processing:\n{e}")
            
        finally:
            self.master.config(cursor="")

# ==============================================================================
# SECTION 4: MAIN EXECUTION BLOCK
# ==============================================================================

if __name__ == '__main__':
    
    # The application starts here, parameters are handled by the GUI
    root = tk.Tk()
    app = DenoiseApp(root)
    root.mainloop()