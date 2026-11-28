from app.services.parser import parse_code_content


def test_python_symbol_parsing():
    py_code = '''
"""Module docstring."""

import os
from typing import List

class RecordManager:
    """Class for managing records."""
    
    def __init__(self, name: str):
        self.name = name

    def sort_records(self, items: List[int]) -> List[int]:
        """Sort items in ascending order."""
        return sorted(items)

def calculate_checksum(data: str) -> int:
    return len(data)
'''
    result = parse_code_content(py_code, "Python")
    assert result.language == "Python"
    assert len(result.imports) >= 2
    sym_names = {s.name: s for s in result.symbols}

    assert "RecordManager" in sym_names
    assert sym_names["RecordManager"].symbol_type == "class"

    assert "RecordManager.sort_records" in sym_names
    assert sym_names["RecordManager.sort_records"].symbol_type == "method"
    assert "Sort items in ascending order" in (sym_names["RecordManager.sort_records"].docstring or "")

    assert "calculate_checksum" in sym_names
    assert sym_names["calculate_checksum"].symbol_type == "function"


def test_typescript_javascript_symbol_parsing():
    ts_code = '''
import { useState } from 'react';

export interface UserProps {
    id: string;
    name: string;
}

export class UserService {
    fetchUser(id: string) {
        return { id, name: "Alice" };
    }
}

export function sortRecords(records: any[]) {
    return records.sort();
}
'''
    result = parse_code_content(ts_code, "TypeScript")
    assert result.language == "TypeScript"
    assert len(result.imports) >= 1
    sym_names = {s.name: s for s in result.symbols}

    assert "UserProps" in sym_names
    assert sym_names["UserProps"].symbol_type == "interface"

    assert "UserService" in sym_names
    assert sym_names["UserService"].symbol_type == "class"

    assert "sortRecords" in sym_names
    assert sym_names["sortRecords"].symbol_type == "function"


def test_java_symbol_parsing():
    java_code = '''
package com.example;

import java.util.List;

public class Sorter {
    public void sortItems(List<String> items) {
        items.sort(null);
    }
}
'''
    result = parse_code_content(java_code, "Java")
    assert result.language == "Java"
    sym_names = {s.name: s for s in result.symbols}
    assert "Sorter" in sym_names
    assert "Sorter.sortItems" in sym_names


def test_go_symbol_parsing():
    go_code = '''
package main

import "fmt"

type Server struct{}

func (s *Server) Start() error {
    return nil
}

func SortSlice(slice []int) []int {
    return slice
}
'''
    result = parse_code_content(go_code, "Go")
    assert result.language == "Go"
    sym_names = {s.name: s for s in result.symbols}
    assert "SortSlice" in sym_names
    assert sym_names["SortSlice"].symbol_type == "function"
