import asyncio
import json
import os
import pandas as pd
from config import wb_parsed_goods_path

class JsonBatchSaver:
    def __init__(self, filename, batch_size=10):
        self.filename = filename
        self.batch_size = batch_size
        self.buffer = []

        if not os.path.exists(self.filename):
            with open(self.filename, 'w', encoding='utf-8') as f:
                json.dump([], f)

    async def add_product(self, product_data: dict):
        """Добавляет товар в буфер. Если буфер полон — записывает в файл."""
        self.buffer.append(product_data)

        if len(self.buffer) >= self.batch_size:
            await self.save_to_disk()

    async def save_to_disk(self):
        """Асинхронная запись буфера в файл"""
        if not self.buffer:
            return

        await asyncio.to_thread(self._write_sync)

        print(f"Сохранено {len(self.buffer)} товаров в {self.filename}")
        self.buffer = []  # Очищаем буфер

    def _write_sync(self):
        """Синхронная логика чтения и записи JSON."""
        current_data = []

        if os.path.exists(self.filename) and os.path.getsize(self.filename) > 0:
            try:
                with open(self.filename, 'r', encoding='utf-8') as f:
                    current_data = json.load(f)
            except json.JSONDecodeError:
                current_data = []

        current_data.extend(self.buffer)

        with open(self.filename, 'w', encoding='utf-8') as f:
            json.dump(current_data, f, ensure_ascii=False, indent=4)

    async def finalize(self):
        """Сохраняет остатки (если в буфере осталось меньше 10 товаров)."""
        if self.buffer:
            await self.save_to_disk()


class JsonToXLSX:
    def __init__(self, json_file_path):
        self.json_file_path = json_file_path

        with open(self.json_file_path, 'r', encoding='utf-8') as f:
            self.data = json.load(f)

        self.df = pd.json_normalize(self.data)

    def from_json_to_xlsx(self, filename='all_results.xlsx'):
        self.df.to_excel(filename, index=False, engine='openpyxl')
        print(f"Файл {filename} сохранен!")

    def filter_data(self, filename):
        self.df['price'] = pd.to_numeric(self.df['price'], errors='coerce')
        self.df['rating'] = pd.to_numeric(self.df['rating'], errors='coerce')
        self.df = self.df[
            (self.df['rating'] >= 4.5) &
            (self.df['price'] <= 10000) &
            (self.df['characteristics.Страна производства'] == 'Россия')]
        self.from_json_to_xlsx(filename)


if __name__ == "__main__":
    saver = JsonToXLSX(json_file_path=wb_parsed_goods_path)
    saver.from_json_to_xlsx()
    saver.filter_data(filename='filtred_results.xlsx')

