from setuptools import setup, find_packages

setup(
    name="community-cli",
    version="1.0.0",
    description="社交互动平台社区管理员命令行工具",
    packages=find_packages(),
    install_requires=[
        "click>=8.1.0",
        "rich>=13.0.0",
        "pyyaml>=6.0",
        "pandas>=2.0.0",
        "python-dateutil>=2.8.0",
    ],
    entry_points={
        "console_scripts": [
            "community-cli=community_cli.cli:main",
        ],
    },
    python_requires=">=3.8",
)
