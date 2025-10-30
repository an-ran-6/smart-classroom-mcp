from setuptools import setup, find_packages

setup(
    name="smart-classroom-mcp",
    version="1.0.0",
    description="MCP server for Smart Classroom IoT devices",
    author="Smart Classroom",
    author_email="admin@example.com",
    packages=find_packages(),
    install_requires=[
        "paho-mqtt>=1.6.1",
    ],
    entry_points={
        'console_scripts': [
            'smart-classroom-mcp=server:main',
        ],
    },
    python_requires=">=3.8",
)
