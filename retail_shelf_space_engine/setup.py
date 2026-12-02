from setuptools import setup, find_packages

setup(
    name="shelf_etl",
    version="0.1.0",
    description="PySpark ETL & Audit module for Retail Shelf-Space Allocation",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    python_requires=">=3.9",
)
