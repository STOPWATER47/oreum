"""3D 탐색 지도를 Streamlit 컴포넌트로 등록 (일반 모듈 안에서 한 번만 등록해야 함)
페이지 스크립트(views/*.py) 안에서 declare_component 를 부르면 Streamlit 이 모듈을 찾지 못해 오류가 난다."""
import streamlit.components.v1 as components

from components.explore_build import build_component

explore = components.declare_component("oreum_explore", path=str(build_component()))
