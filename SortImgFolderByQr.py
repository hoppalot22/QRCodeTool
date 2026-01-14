import os
import sys
from qreader import QReader
import qrcode
import traceback
import cv2
import numpy as np
import shutil
import platform
import random
import time
import docx
import io
from pathlib import Path


class QRCreator:
    def __init__(self, output_folder):
        self.output_folder = output_folder    
    
    def createQRCode(self, data):
        # create qr code image as numpy array
        qr_image = qrcode.make(data).get_image()
        print(qr_image)
        qr_image = np.asarray(qr_image.convert("RGB"))
        return qr_image

    def createNonQRImage(self, text, width=500, height=300, 
                           font=cv2.FONT_HERSHEY_SIMPLEX, font_scale=1, color=(255, 255, 255), 
                           thickness=2, bg_color=(0, 0, 0)):
        img = np.full((height, width, 3), bg_color, dtype=np.uint8)

        # Get text size to center it
        text_size, _ = cv2.getTextSize(text, font, font_scale, thickness)
        text_x = (width - text_size[0]) // 2
        text_y = (height + text_size[1]) // 2

        # Put text on image
        cv2.putText(img, text, (text_x, text_y), font, font_scale, color, thickness, cv2.LINE_AA)

        return img

    def SaveQRCode(self, data, filename):
        qr_image = self.createQRCode(data)
        if not os.path.exists(self.output_folder):
            os.makedirs(self.output_folder)
        cv2.imwrite(os.path.join(self.output_folder, filename), qr_image)

    def SaveSample(self, sample, timeDelay = True):
        for filename, image in sample:
            if not os.path.exists(self.output_folder):
                os.makedirs(self.output_folder)
            cv2.imwrite(os.path.join(self.output_folder, filename), image)
            print("Saved: ", filename)
            time.sleep(0.1 if timeDelay else 0)

    def SaveToWordDoc(self, sample):
        #save sample images to a Word document in a grid/table layout, each with its filename as caption and 1x1 inch size
        doc = docx.Document()
        table = doc.add_table(rows=1, cols=4)
        for i, [filename, image] in enumerate(sample):
            # Add image to table cell
            if i >= 4:
                table.add_row()
            cell = table.rows[i//4].cells[i % 4]
            cell.width = docx.shared.Inches(1.25)
            cell.height = docx.shared.Inches(1.25)
            image_stream = cv2.imencode('.png', image)[1].tobytes()
            image_file = io.BytesIO(image_stream)
            paragraph = cell.paragraphs[0]
            run = paragraph.add_run()
            run.add_picture(image_file, width=docx.shared.Inches(1), height=docx.shared.Inches(1))
            paragraph.add_run(filename)

        doc.save(os.path.join(self.output_folder, "QRCode_Sample.docx"))

    def generateSample(self, n = 10, mixed = True):
        sample = []
        for _ in range(n):

            randCat = random.randint(1, 3)
            randSubCat = random.choice(['A', 'B', 'C'])
            randItem = random.randint(1, 5)

            data = f"Category{randCat} Subcategory{randSubCat} Item{randItem:03d}"
            filename = f"QRCode_{randCat}_{randSubCat}_{randItem:03d}.png"

            sample.append([filename, self.createQRCode(data)])
            if mixed:
                for j in range(random.randint(1, 6)):
                    non_qr_image = self.createNonQRImage(f"Non-QR Image {randCat}_{randSubCat}_{randItem:03d}_{j+1}")
                    non_qr_filename = f"NonQR_{randCat}_{randSubCat}_{randItem:03d}_{j+1}.png"
                    sample.append([non_qr_filename, non_qr_image])
                    print("Created Non-QR Code: ", non_qr_filename)
        return sample


class QRCodeSorter:
    def __init__(self, input_folder, output_folder):
        self.input_folder = input_folder
        self.output_folder = output_folder
    
    
    def create_image_with_text(self, text, width=500, height=300, 
                           font=cv2.FONT_HERSHEY_SIMPLEX, 
                           font_scale=1, color=(255, 255, 255), 
                           thickness=2, bg_color=(0, 0, 0)):
        
        img = np.full((height, width, 3), bg_color, dtype=np.uint8)

        # Get text size to center it
        text_size, _ = cv2.getTextSize(text, font, font_scale, thickness)
        text_x = (width - text_size[0]) // 2
        text_y = (height + text_size[1]) // 2

        # Put text on image
        cv2.putText(img, text, (text_x, text_y), font, font_scale, color, thickness, cv2.LINE_AA)

        return img


    def SortImages(self):
        if not os.path.exists(self.output_folder):
            os.makedirs(self.output_folder)

        reader = QReader()
        qr_data = None
        dest_folder = os.path.join(self.output_folder, "Unsorted")

        fileNames = []
        filesByDate = []

        for dirpath, _, filenames in os.walk(self.input_folder):
            
            for filename in filenames:
                filePath = os.path.join(dirpath, filename)

                if platform.system() == 'Windows':
                    # On Windows, st_ctime is the creation time
                    creation_time = os.path.getctime(filePath)
                    filesByDate.append([filePath, creation_time])
                    fileNames.append(filePath)
                else:
                    # On Unix, try st_birthtime if available (macOS, some BSDs)
                    stat_info = os.stat(filePath)
                    if hasattr(stat_info, 'st_birthtime'):
                        creation_time = stat_info.st_birthtime
                        filesByDate.append([filePath, creation_time])
                        fileNames.append(filePath)
                    else:
                        # Fallback: metadata change time (not true creation time)
                        print(f"Could not determine creation time for file {filename}")

        filesByDate.sort(key=lambda x: x[1])

        print(filesByDate)

        numFiles = len(filesByDate)

        for i, [filePath, creationDate] in enumerate(filesByDate):
            print(f"Reading file: {i+1} of {numFiles}: {round(i/numFiles*100, 2)}% complete - {filePath}")
            assert type(filePath) == str
            if filePath.lower().endswith(('.png', '.jpg', '.jpeg')):
                img = cv2.cvtColor(cv2.imread(filePath), cv2.COLOR_BGR2GRAY)
                decoded = reader.detect_and_decode(image = img)
                decoded = [d for d in decoded if d is not None]
                msg = None
                if len(decoded)>1:
                    print(f"Multiple QR codes found, taking first one -> {filePath}: {decoded}")
                    msg = decoded[0]
                elif len(decoded)==1:
                    msg = decoded[0]
                else:
                    msg = None
                if msg is not None:
                    qr_data = msg.split(" ")
                    dest_folder = os.path.join(self.output_folder, *qr_data)
                    if not os.path.exists(dest_folder):
                        os.makedirs(dest_folder)
                    
                else:
                    pass
                    #print(f"No QR code found in {filePath} adding to {dest_folder if dest_folder else os.path.join(self.output_folder, 'Unsorted')}")
                print(f"Moving {filePath} to {dest_folder}")
                if not os.path.exists(dest_folder):
                    os.makedirs(dest_folder)
                shutil.move(filePath, os.path.join(dest_folder, os.path.basename(filePath)))
        print("Sorting complete.")

def Main():

    draggedFolder = sys.argv[1] if len(sys.argv) > 1 else None
    if draggedFolder and os.path.exists(draggedFolder) and os.path.isdir(draggedFolder):
        inputFolder = draggedFolder
        outputFolder = os.path.join(Path(draggedFolder).parent, "SortedQRCodes")
        mySorter = QRCodeSorter(inputFolder, outputFolder)
        mySorter.SortImages()
        return

if __name__ == "__main__":
    Main()
